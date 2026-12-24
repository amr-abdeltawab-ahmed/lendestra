import { Link, useSearchParams } from 'react-router'
import { usePortfolio, type Figures, type Share } from '../api/loans'
import { day, useI18n } from '../i18n'
import { Figure, Grade, Percent, Repaid, Status } from '../loanui'
import { ButtonLink, Empty, Loaded, Money, Pager, Title } from '../ui'

const byGrade = ['invested', 'waiting', 'returned', 'net_earned', 'defaulted'] as const
const rest = ['waiting', 'returned', 'earned', 'servicing_fees', 'net_earned', 'defaulted'] as const

function Totals({ totals }: { totals: Figures }) {
  const { t } = useI18n()
  return (
    <section className="card p-5 sm:p-6">
      <p className="text-sm text-muted">{t.figure.invested}</p>
      <Money amount={totals.invested} className="mt-1 block text-start text-3xl font-semibold break-all sm:text-4xl rtl:text-right" />
      <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-line pt-4 sm:grid-cols-3">
        {rest.map((name) => <Figure key={name} label={t.figure[name]}><Money amount={totals[name]} /></Figure>)}
      </dl>
      <p className="mt-4 text-xs text-muted">{t.earnedNote}</p>
    </section>
  )
}

function ShareCard({ share }: { share: Share }) {
  const { t } = useI18n()
  return (
    <li>
      <Link to={`/loans/${share.loan}`} className="card block h-full space-y-4 p-4 hover:border-accent motion-safe:transition-colors sm:p-5">
        <div className="flex items-start gap-3">
          <Grade grade={share.grade} />
          <div className="min-w-0 flex-1">
            <p className="font-semibold break-words"><bdi>{share.purpose}</bdi></p>
            <p className="text-sm text-muted">{t.loan} <bdi dir="ltr">#{share.loan}</bdi></p>
            {share.automatic && <p className="text-xs text-muted">{t.byAutoInvest}</p>}
          </div>
          <Status status={share.status} />
        </div>
        <dl className="grid grid-cols-3 gap-3">
          <Figure label={t.yourShare}><Money amount={share.amount} /></Figure>
          <Figure label={t.apr}><Percent value={share.apr} /></Figure>
          {share.next_due && <Figure label={share.status === 'defaulted' ? t.unpaidSince : t.nextDue}>{day(share.next_due)}</Figure>}
        </dl>
        {['active', 'defaulted', 'repaid'].includes(share.status) && <Repaid loan={share} repaid={share.principal_repaid} />}
      </Link>
    </li>
  )
}

export function Portfolio() {
  const { t } = useI18n()
  const [params] = useSearchParams()
  const portfolio = usePortfolio(params.size ? `?${params}` : '')
  return (
    <>
      <Title>{t.nav.portfolio}</Title>
      <Loaded query={portfolio}>
        {(data) =>
          data.count ? (
            <>
              <Totals totals={data.totals} />
              {data.grades.length > 0 && (
                <>
                  <h2 className="mt-8 mb-3 text-lg font-semibold">{t.byGrade}</h2>
                  <ul className="card divide-y divide-line">
                    {data.grades.map((row) => (
                      <li key={row.grade} className="flex items-start gap-3 p-4">
                        <Grade grade={row.grade} />
                        <dl className="grid min-w-0 flex-1 grid-cols-2 gap-3 text-sm sm:grid-cols-5">
                          {byGrade.map((name) => <Figure key={name} label={t.figureShort[name]}><Money amount={row[name]} /></Figure>)}
                        </dl>
                      </li>
                    ))}
                  </ul>
                </>
              )}
              <h2 className="mt-8 mb-3 text-lg font-semibold">{t.myLoans}</h2>
              <ul className="grid grid-cols-1 gap-4 md:grid-cols-2">{data.results.map((share) => <ShareCard key={share.loan} share={share} />)}</ul>
              <Pager count={data.count} />
            </>
          ) : (
            <Empty
              action={
                <div className="flex flex-wrap justify-center gap-3">
                  <ButtonLink to="/market" look="primary">{t.seeMarket}</ButtonLink>
                  <ButtonLink to="/auto-invest">{t.setAutoInvest}</ButtonLink>
                </div>
              }
            >
              {t.noShares}
            </Empty>
          )
        }
      </Loaded>
    </>
  )
}
