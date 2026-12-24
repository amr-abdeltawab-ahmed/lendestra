import { useState } from 'react'
import { useParams } from 'react-router'
import { cancel, useLoan, useSchedule } from '../api/loans'
import { useUser } from '../api/auth'
import { day, useI18n } from '../i18n'
import { Figure, Grade, Percent, Progress, Reasons, Repaid, Schedule, Status, useRateLabel } from '../loanui'
import { Alert, Button, ButtonLink, Confirm, Loaded, Money, Title } from '../ui'

export function Loan() {
  const { t } = useI18n()
  const { id = '' } = useParams()
  const loan = useLoan(id)
  const schedule = useSchedule(id)
  const lender = useUser().data?.role === 'lender'
  const [cancelling, setCancelling] = useState(false)
  const rate = useRateLabel()
  return (
    <Loaded query={loan}>
      {(data) => (
        <>
          <Title action={<Status status={data.status} />}>{t.loan} <bdi dir="ltr">#{data.id}</bdi></Title>
          <section className="card space-y-6 p-5 sm:p-6">
            <div className="flex items-center gap-4">
              <Grade grade={data.grade} className="size-14 text-2xl" />
              <div className="min-w-0">
                <Money amount={data.amount} className="text-3xl font-semibold" />
                <p className="break-words text-muted"><bdi>{data.purpose}</bdi></p>
              </div>
            </div>
            {['active', 'defaulted', 'repaid'].includes(data.status) ? <Repaid loan={data} repaid={data.repaid} /> : <Progress loan={data} shares={data.shares} className="!h-5" />}
            {data.mine && data.overdue !== '0.00' && <Alert>{t.overdue}: <Money amount={data.overdue} /></Alert>}
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <Figure label={rate}><Percent value={data.apr} /></Figure>
              <Figure label={t.duration}>{t.months(data.term_months)}</Figure>
              <Figure label={t.monthlyPayment}><Money amount={data.monthly_payment} /></Figure>
              {data.status === 'open' && <Figure label={t.closes}>{day(data.funding_deadline)}</Figure>}
              {data.mine && <Figure label={t.originationFee}><Money amount={data.origination_fee} /></Figure>}
              {lender && <Figure label={t.yourShare}><Money amount={data.committed} />{data.automatic && <span className="block text-xs font-normal text-muted">{t.byAutoInvest}</span>}</Figure>}
            </dl>
            {data.status === 'open' && lender && <ButtonLink to={`/loans/${data.id}/fund`} look="primary" className="max-sm:w-full">{t.fund}</ButtonLink>}
            {data.mine && (data.status === 'active' || data.status === 'defaulted') && <ButtonLink to={`/loans/${data.id}/repay`} look="primary" className="max-sm:w-full">{t.repay}</ButtonLink>}
            {data.status === 'open' && data.mine && <Button onClick={() => setCancelling(true)}>{t.cancelLoan}</Button>}
          </section>
          {data.score_reasons.length > 0 && (
            <section className="card mt-4 p-5">
              <h2 className="mb-2 font-semibold">{t.whyGrade}</h2>
              <Reasons reasons={data.score_reasons} />
            </section>
          )}
          <Loaded query={schedule}>
            {(rows) =>
              rows.length > 0 && (
                <>
                  <h2 className="mt-8 mb-1 text-lg font-semibold">{t.schedule}</h2>
                  {data.status === 'open' && <p className="mb-3 text-sm text-muted">{t.previewNote}</p>}
                  <Schedule rows={rows} />
                </>
              )
            }
          </Loaded>
          {cancelling && (
            <Confirm title={t.cancelLoan} done={t.cancelled} onClose={() => setCancelling(false)} run={() => cancel(data.id)}>
              <p className="text-sm">{t.cancelQuestion}</p>
            </Confirm>
          )}
        </>
      )}
    </Loaded>
  )
}
