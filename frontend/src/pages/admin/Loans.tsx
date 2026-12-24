import { Link, useSearchParams } from 'react-router'
import { useAdminLoans, type AdminLoan } from '../../api/admin'
import { day, useI18n } from '../../i18n'
import { Figure, Grade, Percent, Status } from '../../loanui'
import { Empty, Loaded, Money, Pager, Select, Title } from '../../ui'

function Card({ loan }: { loan: AdminLoan }) {
  const { t } = useI18n()
  return (
    <li>
      <Link to={`/loans/${loan.id}`} className="card block h-full space-y-4 p-4 hover:border-accent motion-safe:transition-colors sm:p-5">
        <div className="flex items-start gap-3">
          <Grade grade={loan.grade} />
          <div className="min-w-0 flex-1">
            <p className="font-semibold break-words"><bdi>{loan.borrower}</bdi></p>
            <p className="text-sm text-muted">{t.loan} <bdi dir="ltr">#{loan.id}</bdi></p>
          </div>
          <Status status={loan.status} />
        </div>
        <dl className="grid grid-cols-3 gap-3 text-sm">
          <Figure label={t.amount}><Money amount={loan.amount} /></Figure>
          <Figure label={t.raised}><Money amount={loan.raised} /></Figure>
          <Figure label={t.interestRate}><Percent value={loan.apr} /></Figure>
          {loan.next_due && <Figure label={loan.days_late ? t.unpaidSince : t.nextDue}>{day(loan.next_due)}</Figure>}
          {loan.days_late > 0 && <Figure label={t.daysLate}><bdi dir="ltr" className="text-bad">{loan.days_late}</bdi></Figure>}
        </dl>
      </Link>
    </li>
  )
}

export function Loans() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const loans = useAdminLoans(params.size ? `?${params}` : '')
  const set = (name: string, value: string) =>
    setParams((previous) => {
      previous.delete('page')
      if (value) previous.set(name, value)
      else previous.delete(name)
      return previous
    })
  return (
    <>
      <Title>{t.nav.loans}</Title>
      <div className="card mb-5 grid grid-cols-2 gap-3 p-4 sm:max-w-md">
        <Select label={t.statusLabel} value={params.get('status') ?? ''} onChange={(e) => set('status', e.target.value)}>
          <option value="">{t.all}</option>
          {Object.entries(t.status).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
        <Select label={t.lateness} value={params.get('overdue') ?? ''} onChange={(e) => set('overdue', e.target.value)}>
          <option value="">{t.all}</option>
          <option value="true">{t.lateOnly}</option>
        </Select>
      </div>
      <p className="mb-4 text-xs text-muted">{t.lateNote}</p>
      <Loaded query={loans}>
        {(page) =>
          page.count ? (
            <>
              <ul className="grid grid-cols-1 gap-4 md:grid-cols-2">{page.results.map((loan) => <Card key={loan.id} loan={loan} />)}</ul>
              <Pager count={page.count} />
            </>
          ) : (
            <Empty>{params.has('status') || params.has('overdue') ? t.noMatches : t.noLoansYet}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
