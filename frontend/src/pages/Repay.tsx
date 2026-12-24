import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router'
import { pay, payOff, useLoan, usePayoff, type LoanDetail } from '../api/loans'
import { useWallet } from '../api/wallet'
import { typedAmount, useI18n } from '../i18n'
import { Figure, Repaid } from '../loanui'
import { Button, ButtonLink, Confirm, Empty, Field, Loaded, Money, Title } from '../ui'

function Forms({ loan }: { loan: LoanDetail }) {
  const { t } = useI18n()
  const wallet = useWallet()
  const payoff = usePayoff(loan.id)
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const [invalid, setInvalid] = useState(false)
  // What is being confirmed: the amount as it was shown, and which way it pays.
  const [asking, setAsking] = useState<{ amount: string; whole: boolean }>()

  function submit(event: FormEvent) {
    event.preventDefault()
    const amount = typedAmount(text)
    setInvalid(!amount)
    if (amount) setAsking({ amount, whole: false })
  }

  return (
    <>
      <p className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
        <span>{t.inWallet}: {wallet.data && <Money amount={wallet.data.balance} className="font-semibold text-ink" />}</span>
        <ButtonLink to="/wallet" look="ghost">{t.nav.wallet}</ButtonLink>
      </p>
      <form onSubmit={submit} className="card space-y-4 p-5">
        <dl className="grid grid-cols-2 gap-4">
          <Figure label={t.payableNow}><Money amount={loan.payable} className="text-xl" /></Figure>
          {loan.overdue !== '0.00' && <Figure label={t.overdue}><Money amount={loan.overdue} className="text-xl text-bad" /></Figure>}
        </dl>
        {loan.payable === '0.00' ? (
          <p className="text-sm text-muted">{t.nothingToPay}</p>
        ) : (
          <>
            <Field label={t.amount} value={text} onChange={(e) => setText(e.target.value)} inputMode="decimal" autoComplete="off" dir="ltr" placeholder="0.00" hint={t.payableNote} error={invalid ? t.amountError : undefined} />
            <div className="flex flex-wrap gap-3">
              {loan.overdue !== '0.00' && <Button onClick={() => setText(loan.overdue)}>{t.payOverdue}</Button>}
              <Button onClick={() => setText(loan.payable)}>{t.payNext}</Button>
              <Button type="submit" look="primary" className="grow">{t.continue}</Button>
            </div>
          </>
        )}
      </form>
      <section className="card space-y-4 p-5">
        <div>
          <h2 className="font-semibold">{t.payoffTitle}</h2>
          <p className="mt-1 text-sm text-muted">{t.payoffNote}</p>
        </div>
        <Loaded query={payoff}>
          {(quote) => (
            <>
              <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                <Figure label={t.principal}><Money amount={quote.principal} /></Figure>
                <Figure label={t.interest}><Money amount={quote.interest} /></Figure>
                <Figure label={t.lateFees}><Money amount={quote.fees} /></Figure>
                <Figure label={t.totalToPay}><Money amount={quote.amount} className="text-xl" /></Figure>
              </dl>
              <Button className="max-sm:w-full" onClick={() => setAsking({ amount: quote.amount, whole: true })}>{t.payoffButton}</Button>
            </>
          )}
        </Loaded>
      </section>
      {asking && (
        <Confirm
          title={asking.whole ? t.payoffTitle : t.repay}
          done={asking.whole ? t.paidOff : t.paid}
          onClose={() => setAsking(undefined)}
          run={async () => {
            await (asking.whole ? payOff : pay)(loan.id, asking.amount)
            void navigate(`/loans/${loan.id}`)
          }}
        >
          <p className="rounded-xl bg-soft p-4 text-center text-sm">
            {asking.whole ? t.payoffQuestion : t.payQuestion}
            <Money amount={asking.amount} className="mt-1 block text-3xl font-semibold" />
          </p>
        </Confirm>
      )}
    </>
  )
}

export function Repay() {
  const { t } = useI18n()
  const { id = '' } = useParams()
  const loan = useLoan(id)
  return (
    <>
      <Title>{t.repay}</Title>
      <Loaded query={loan}>
        {(data) =>
          data.status === 'active' || data.status === 'defaulted' ? (
            <div className="max-w-xl space-y-4">
              <Repaid loan={data} repaid={data.repaid} />
              <Forms loan={data} />
            </div>
          ) : (
            <Empty action={<ButtonLink to={`/loans/${data.id}`}>{t.seeLoan}</ButtonLink>}>{t.noRepayment}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
