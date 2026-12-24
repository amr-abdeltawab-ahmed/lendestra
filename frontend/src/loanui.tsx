/** The pieces that show a loan: its grade, state, funding bar and schedule. */
import { Link } from 'react-router'
import { useUser } from './api/auth'
import type { Instalment, Loan, LoanStatus, Reason } from './api/loans'
import { day, useI18n } from './i18n'
import { FundingBar, Money } from './ui'

const grades: Record<string, string> = { A: 'bg-accent text-on-accent', B: 'bg-accent/70 text-on-accent', C: 'bg-warn/25 text-warn', D: 'bg-warn/40 text-ink', E: 'bg-bad/20 text-bad' }

/** A letter on a tile: the colour only repeats what the letter says. */
export function Grade({ grade, className = 'size-11 text-xl' }: { grade: string; className?: string }) {
  const { t } = useI18n()
  return (
    <span role="img" aria-label={`${t.grade} ${grade}`} className={`grid shrink-0 place-items-center rounded-xl font-semibold ${grades[grade]} ${className}`}>
      {grade}
    </span>
  )
}

const tones: Record<LoanStatus, string> = { open: 'bg-accent/12 text-accent', active: 'bg-accent text-on-accent', repaid: 'bg-soft text-ink', cancelled: 'bg-soft text-muted', expired: 'bg-soft text-muted', defaulted: 'bg-bad/15 text-bad' }

export function Status({ status }: { status: LoanStatus }) {
  const { t } = useI18n()
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${tones[status]}`}>{t.status[status]}</span>
}

export const Percent = ({ value }: { value: string }) => <bdi dir="ltr">{value.replace(/\.00$/, '')}%</bdi>

/** The same rate is a return to a lender and a cost to everyone else. */
export function useRateLabel() {
  const { t } = useI18n()
  return useUser().data?.role === 'lender' ? t.apr : t.interestRate
}

export function Figure({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-0.5 font-semibold">{children}</dd>
    </div>
  )
}

export function Progress({ loan, shares = [loan.raised], className }: { loan: Loan; shares?: string[]; className?: string }) {
  const { t } = useI18n()
  return (
    <div>
      <p className="mb-2 flex flex-wrap justify-between gap-x-3 text-sm">
        <span><Money amount={loan.raised} className="font-semibold" /> {t.fundedOf} <Money amount={loan.amount} /></span>
        {loan.status === 'open' && <span className="text-muted"><Money amount={loan.remaining} /> {t.toGo}</span>}
      </p>
      {/* The numbers only size the picture. */}
      <FundingBar shares={shares.map(Number)} total={Number(loan.amount)} label={t.funding} className={className} />
    </div>
  )
}

export function LoanCard({ loan }: { loan: Loan }) {
  const { t } = useI18n()
  const rate = useRateLabel()
  return (
    <li>
      <Link to={`/loans/${loan.id}`} className="card block h-full space-y-4 p-4 hover:border-accent motion-safe:transition-colors sm:p-5">
        <div className="flex items-start gap-3">
          <Grade grade={loan.grade} />
          <div className="min-w-0 flex-1">
            <p className="font-semibold break-words"><bdi>{loan.purpose}</bdi></p>
            <p className="text-sm text-muted">{t.months(loan.term_months)}</p>
            <p className="text-sm text-muted">{rate}: <Percent value={loan.apr} /></p>
          </div>
          <Status status={loan.status} />
        </div>
        {/* Funding is news only while the listing is open; a full bar on a running loan reads as repaid. */}
        {loan.status === 'open' ? <Progress loan={loan} /> : <p><Money amount={loan.amount} className="text-xl font-semibold" /></p>}
        {loan.status === 'open' && (
          <p className="flex flex-wrap justify-between gap-x-3 text-xs text-muted">
            <span>{t.lenders(loan.lenders)}</span>
            <span>{t.closes} {day(loan.funding_deadline)}</span>
          </p>
        )}
      </Link>
    </li>
  )
}

/** How much of the principal has come back. */
export function Repaid({ loan, repaid }: { loan: Pick<Loan, 'amount'>; repaid: string }) {
  const { t } = useI18n()
  return (
    <div>
      <p className="mb-2 text-sm"><Money amount={repaid} className="font-semibold" /> {t.fundedOf} <Money amount={loan.amount} /> {t.repaidSuffix}</p>
      <FundingBar shares={[Number(repaid)]} total={Number(loan.amount)} label={t.repaidLabel} className="!h-5" />
    </div>
  )
}

const states = { due: 'bg-warn/20 text-warn', late: 'bg-bad/15 text-bad', paid: 'bg-accent/12 text-accent' }

export function Reasons({ reasons }: { reasons: Reason[] }) {
  const { t } = useI18n()
  return (
    <ul className="divide-y divide-line text-sm">
      {reasons.map(({ code, points }) => (
        <li key={code} className="flex justify-between gap-3 py-2">
          <span>{t.reason[code as keyof typeof t.reason]}</span>
          <span className="font-semibold"><bdi dir="ltr">+{points}</bdi></span>
        </li>
      ))}
    </ul>
  )
}

const columns = 'md:grid md:grid-cols-[3rem_minmax(0,1.3fr)_repeat(4,minmax(0,1fr))] md:items-center md:gap-3'

export function Schedule({ rows }: { rows: Instalment[] }) {
  const { t } = useI18n()
  const money = ['payment', 'principal', 'interest', 'balance'] as const
  return (
    <div className="card overflow-hidden">
      <div aria-hidden className={`hidden border-b border-line px-5 py-3 text-xs font-semibold text-muted ${columns}`}>
        <span>#</span>
        <span>{t.due}</span>
        {money.map((key) => <span key={key} className="text-end">{t[key]}</span>)}
      </div>
      <ul className="divide-y divide-line text-sm">
        {rows.map((row) => (
          <li key={row.number} className={`grid grid-cols-2 gap-x-3 gap-y-1 px-4 py-3 md:px-5 ${columns}`}>
            <span className="font-semibold max-md:hidden">{row.number}</span>
            <span className="max-md:font-semibold">
              <span className="inline-block whitespace-nowrap"><span className="md:hidden">{row.number}. </span>{day(row.due_date)}</span>
              {row.state !== 'upcoming' && <span className={`ms-2 rounded-full px-2 py-0.5 text-xs font-semibold whitespace-nowrap ${states[row.state]}`}>{t.state[row.state]}</span>}
            </span>
            {money.map((key) => (
              <span key={key} className={`md:text-end ${key === 'payment' ? 'font-semibold max-md:text-end' : 'text-muted'}`}>
                <span className={key === 'payment' ? 'sr-only' : 'md:sr-only'}>{t[key]}: </span>
                <Money amount={row[key]} />
              </span>
            ))}
            {(row.late_fee !== '0.00' || (row.state !== 'paid' && row.paid !== '0.00')) && (
              <span className="col-span-2 flex flex-wrap gap-x-4 text-xs md:col-span-5 md:col-start-2">
                {row.late_fee !== '0.00' && <span className="text-bad">{t.lateFee}: <Money amount={row.late_fee} /></span>}
                {row.state !== 'paid' && row.paid !== '0.00' && <span>{t.paidSoFar}: <Money amount={row.paid} /></span>}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
