import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router'
import { commit, useLoan, type LoanDetail } from '../api/loans'
import { useWallet } from '../api/wallet'
import { typedAmount, useI18n } from '../i18n'
import { Grade, Percent, Progress } from '../loanui'
import { Button, ButtonLink, Confirm, Empty, Field, Loaded, Money, SimulatedTag, Title } from '../ui'

function Share({ loan }: { loan: LoanDetail }) {
  const { t } = useI18n()
  const wallet = useWallet()
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const [invalid, setInvalid] = useState(false)
  const [amount, setAmount] = useState<string>()

  function submit(event: FormEvent) {
    event.preventDefault()
    setInvalid(!typedAmount(text))
    setAmount(typedAmount(text))
  }

  return (
    <>
      <form onSubmit={submit} className="card mt-4 space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-muted">{t.inWallet}: {wallet.data && <Money amount={wallet.data.balance} className="font-semibold text-ink" />}</p>
          <SimulatedTag />
        </div>
        <Field label={t.amount} value={text} onChange={(e) => setText(e.target.value)} inputMode="decimal" autoComplete="off" dir="ltr" placeholder="0.00" hint={t.shareHint} error={invalid ? t.amountError : undefined} />
        <div className="flex flex-wrap gap-3">
          <Button onClick={() => setText(loan.remaining)}>{t.fillRest}</Button>
          <Button type="submit" look="primary" className="grow">{t.continue}</Button>
        </div>
      </form>
      {amount && (
        <Confirm
          title={t.fund}
          done={t.committed}
          onClose={() => setAmount(undefined)}
          run={async () => {
            await commit(loan.id, amount)
            void navigate(`/loans/${loan.id}`)
          }}
        >
          <p className="rounded-xl bg-soft p-4 text-center text-sm">
            {t.fundQuestion}
            <Money amount={amount} className="mt-1 block text-3xl font-semibold" />
          </p>
        </Confirm>
      )}
    </>
  )
}

export function Fund() {
  const { t } = useI18n()
  const { id = '' } = useParams()
  const loan = useLoan(id)
  return (
    <>
      <Title>{t.fund}</Title>
      <Loaded query={loan}>
        {(data) =>
          data.status === 'open' ? (
            <div className="max-w-xl">
              <section className="card space-y-4 p-5">
                <div className="flex items-center gap-3">
                  <Grade grade={data.grade} />
                  <div className="min-w-0">
                    <p className="font-semibold break-words"><bdi>{data.purpose}</bdi></p>
                    <p className="text-sm text-muted">{t.months(data.term_months)}</p>
                    <p className="text-sm text-muted">{t.apr}: <Percent value={data.apr} /></p>
                  </div>
                </div>
                <Progress loan={data} shares={data.shares} />
              </section>
              <Share loan={data} />
            </div>
          ) : (
            <Empty action={<ButtonLink to={`/loans/${data.id}`}>{t.seeLoan}</ButtonLink>}>{t.notOpen}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
