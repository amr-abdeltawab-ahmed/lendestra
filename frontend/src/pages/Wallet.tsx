import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { move, useStatement, useWallet, type Move } from '../api/wallet'
import { typedAmount, useI18n } from '../i18n'
import { Alert, Button, Dialog, Empty, Field, FundingBar, Loaded, Money, SimulatedTag, Title, moneyError, textLink, toast } from '../ui'
import { Rows } from './Statement'

/** Amount, then a confirmation, then one request under one Idempotency-Key. */
function MoveDialog({ kind, limit, onClose }: { kind: Move; limit?: string; onClose: () => void }) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const [amount, setAmount] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [invalid, setInvalid] = useState(false)
  const deposit = kind === 'deposits'
  const send = useMutation({
    mutationFn: () => move(kind, typedAmount(amount)!),
    onSuccess: () => {
      toast(deposit ? t.deposited : t.withdrawn)
      onClose()
    },
    onSettled: () => Promise.all([queryClient.invalidateQueries({ queryKey: ['wallet'] }), queryClient.invalidateQueries({ queryKey: ['statement'] })]),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (confirming) return send.mutate()
    setInvalid(!typedAmount(amount))
    setConfirming(!!typedAmount(amount))
  }

  return (
    <Dialog title={<>{deposit ? t.deposit : t.withdraw}<SimulatedTag /></>} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Alert>{moneyError(send.error, t)}</Alert>
        {confirming ? (
          <div className="rounded-xl bg-soft p-4 text-center">
            <p className="text-sm text-muted">{deposit ? t.confirmDeposit : t.confirmWithdraw}</p>
            <Money amount={typedAmount(amount)!} className="mt-1 block text-3xl font-semibold" />
          </div>
        ) : (
          <Field
            label={t.amount}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            inputMode="decimal"
            autoComplete="off"
            autoFocus
            dir="ltr"
            placeholder="0.00"
            error={invalid ? t.amountError : undefined}
          />
        )}
        {!confirming && limit && <p className="text-sm text-muted">{t.depositLimit} <Money amount={limit} /></p>}
        <div className="flex gap-3">
          {confirming && <Button onClick={() => { send.reset(); setConfirming(false) }} disabled={send.isPending}>{t.back}</Button>}
          <Button type="submit" look="primary" className="grow" disabled={send.isPending}>
            {send.isPending ? t.working : confirming ? t.confirm : t.continue}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}

export function Wallet() {
  const { t } = useI18n()
  const wallet = useWallet()
  const recent = useStatement('')
  const [open, setOpen] = useState<Move>()
  return (
    <>
      <Title>{t.nav.wallet}</Title>
      <Loaded query={wallet}>
        {(data) => (
          <section className="rounded-2xl bg-navy p-5 text-white shadow-lg sm:p-8">
            <p className="text-sm text-white/70">{t.balance}</p>
            <Money amount={data.balance} className="mt-1 block text-start text-4xl font-semibold break-all sm:text-5xl rtl:text-right" />
            <div className="mt-6 flex flex-wrap gap-3">
              <Button look="primary" className="grow [--accent:#2dd4bf] [--on-accent:#04211d] sm:grow-0" onClick={() => setOpen('deposits')}>{t.deposit}</Button>
              <Button look="onNavy" className="grow sm:grow-0" onClick={() => setOpen('withdrawals')}>{t.withdraw}</Button>
            </div>
            <div className="mt-8 border-t border-white/15 pt-4">
              <p className="mb-2 flex flex-wrap justify-between gap-x-4 text-sm text-white/70">
                <span>{t.today}: <Money amount={data.deposited_today} className="text-white" /></span>
                <span>{t.dailyLimit}: <Money amount={data.daily_deposit_limit} /></span>
              </p>
              <FundingBar shares={[Number(data.deposited_today)]} total={Number(data.daily_deposit_limit)} label={t.today} className="text-white [--accent:#2dd4bf]" />
            </div>
          </section>
        )}
      </Loaded>
      {open && <MoveDialog kind={open} limit={open === 'deposits' ? wallet.data?.deposit_limit : undefined} onClose={() => setOpen(undefined)} />}
      <div className="mt-8 mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold">{t.recent}</h2>
        <Link to="/wallet/statement" className={`text-sm ${textLink}`}>{t.seeAll}</Link>
      </div>
      <Loaded query={recent}>{(page) => (page.count ? <Rows rows={page.results.slice(0, 5)} /> : <Empty>{t.noActivity}</Empty>)}</Loaded>
    </>
  )
}
