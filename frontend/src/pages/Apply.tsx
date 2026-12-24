import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { apply, quote, type Terms } from '../api/loans'
import { declare, useCredit, type Credit } from '../api/me'
import { typedAmount, useI18n } from '../i18n'
import { Figure, Grade, Percent, Reasons, Schedule } from '../loanui'
import { Alert, Button, Confirm, Field, Loaded, Money, SimulatedTag, Title, errorText, fieldError } from '../ui'

/** What the borrower declares, and the grade the simulated scorecard gives it. */
function Figures({ credit }: { credit: Credit }) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const save = useMutation({ mutationFn: declare, onSuccess: () => queryClient.invalidateQueries() })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const text = (name: string) => typedAmount(String(values.get(name))) ?? String(values.get(name))
    save.mutate({ monthly_income: text('monthly_income'), monthly_debt: text('monthly_debt'), employment_months: text('employment_months') || '0' })
  }

  const amounts = [['monthly_income', t.income, credit.monthly_income], ['monthly_debt', t.debt, credit.monthly_debt]] as const
  return (
    <div className="grid items-start gap-4 md:grid-cols-2">
      <form onSubmit={submit} className="card space-y-4 p-5">
        <h2 className="text-lg font-semibold">{t.yourFigures}</h2>
        <Alert>{errorText(save.error, t)}</Alert>
        {amounts.map(([name, label, value]) => (
          <Field key={name} label={label} name={name} required inputMode="decimal" dir="ltr" defaultValue={value ?? ''} error={fieldError(save.error, name)} />
        ))}
        <Field label={t.monthsEmployed} name="employment_months" required type="number" min={0} max={720} dir="ltr" defaultValue={credit.employment_months ?? ''} error={fieldError(save.error, 'employment_months')} />
        <Button type="submit" disabled={save.isPending}>{t.seeGrade}</Button>
      </form>
      {credit.declared && (
        <section className="card space-y-4 p-5">
          <div className="flex items-center gap-3">
            <Grade grade={credit.grade} />
            <div className="me-auto">
              <h2 className="font-semibold">{t.grade} <bdi>{credit.grade}</bdi></h2>
              <p className="text-sm text-muted">{t.score}: <bdi dir="ltr">{credit.score} / 100</bdi></p>
            </div>
            <SimulatedTag />
          </div>
          <dl className="grid grid-cols-2 gap-3">
            <Figure label={t.canBorrow}><Money amount={credit.max_amount} /></Figure>
            <Figure label={t.interestRate}><Percent value={credit.apr} /></Figure>
          </dl>
          <Reasons reasons={credit.reasons} />
        </section>
      )}
    </div>
  )
}

export function Apply() {
  const { t } = useI18n()
  const credit = useCredit()
  const navigate = useNavigate()
  const [terms, setTerms] = useState<Terms & { purpose: string }>()
  const [confirming, setConfirming] = useState(false)
  const preview = useMutation({ mutationFn: quote })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const amount = String(values.get('amount'))
    const next = { amount: typedAmount(amount) ?? amount, term_months: String(values.get('term_months')) }
    setTerms({ ...next, purpose: String(values.get('purpose')) })
    preview.mutate(next)
  }

  return (
    <>
      <Title>{t.applyForLoan}</Title>
      <Loaded query={credit}>{(data) => <Figures credit={data} />}</Loaded>
      {credit.data?.declared && (
        <form onSubmit={submit} onChange={() => preview.reset()} className="card mt-4 grid gap-4 p-5 sm:grid-cols-2">
          <h2 className="text-lg font-semibold sm:col-span-2">{t.yourLoan}</h2>
          <div className="sm:col-span-2 empty:hidden"><Alert>{preview.error && !fieldError(preview.error, 'amount') && errorText(preview.error, t)}</Alert></div>
          <Field label={t.amount} name="amount" required inputMode="decimal" dir="ltr" placeholder="0.00" hint={t.amountRange} error={fieldError(preview.error, 'amount')} />
          <Field label={t.term} name="term_months" required type="number" min={3} max={60} dir="ltr" defaultValue={12} error={fieldError(preview.error, 'term_months')} />
          <div className="sm:col-span-2"><Field label={t.purpose} name="purpose" required maxLength={200} dir="auto" /></div>
          <div><Button type="submit" disabled={preview.isPending}>{t.preview}</Button></div>
        </form>
      )}
      {preview.data && terms && (
        <section className="mt-4 space-y-4">
          <div className="card space-y-4 p-5">
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <Figure label={t.monthlyPayment}><Money amount={preview.data.monthly_payment} /></Figure>
              <Figure label={t.youReceive}><Money amount={preview.data.received} /></Figure>
              <Figure label={t.originationFee}><Money amount={preview.data.origination_fee} /></Figure>
              <Figure label={t.totalRepaid}><Money amount={preview.data.total_repaid} /></Figure>
            </dl>
            <Button look="primary" onClick={() => setConfirming(true)}>{t.listLoan}</Button>
          </div>
          <Schedule rows={preview.data.schedule} />
        </section>
      )}
      {confirming && terms && preview.data && (
        <Confirm
          title={t.listLoan}
          done={t.listed}
          onClose={() => setConfirming(false)}
          run={async () => {
            const { loan } = await apply(terms)
            void navigate(`/loans/${loan}`)
          }}
        >
          <p className="rounded-xl bg-soft p-4 text-center text-sm">
            {t.listQuestion}
            <Money amount={terms.amount} className="mt-1 block text-3xl font-semibold" />
          </p>
        </Confirm>
      )}
    </>
  )
}
