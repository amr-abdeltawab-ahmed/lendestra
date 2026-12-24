import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useReports, useVerifications, type Report } from '../../api/admin'
import { useI18n } from '../../i18n'
import { Figure, Percent } from '../../loanui'
import { Alert, Icon, Loaded, Money, Title, textLink } from '../../ui'

/** One figure with the sentence that defines it. */
function Card({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  return (
    <section className="card p-5">
      <h2 className="text-sm font-semibold">{title}</h2>
      <p className="mb-3 text-xs text-muted">{note}</p>
      {children}
    </section>
  )
}

const big = 'block text-3xl font-semibold rtl:text-right'

function Rate({ value }: { value: string | null }) {
  const { t } = useI18n()
  return value === null ? <p className="text-muted">{t.noFigure}</p> : <p className={big}><Percent value={value} /></p>
}

function Figures({ data }: { data: Report }) {
  const { t } = useI18n()
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      <Card title={t.report.volume} note={t.reportNote.volume}>
        <Money amount={data.volume} className={big} />
        <dl className="mt-3"><Figure label={t.report.paid_out}><bdi dir="ltr">{data.paid_out}</bdi></Figure></dl>
      </Card>
      <Card title={t.report.funding_rate} note={t.reportNote.funding_rate}>
        <Rate value={data.funding_rate} />
        <dl className="mt-3"><Figure label={t.report.listings_ended}><bdi dir="ltr">{data.listings_ended}</bdi></Figure></dl>
      </Card>
      <Card title={t.report.delinquency_rate} note={t.reportNote.delinquency_rate}>
        <Rate value={data.delinquency_rate} />
        <dl className="mt-3 grid grid-cols-2 gap-3">
          <Figure label={t.report.principal_late}><Money amount={data.principal_late} /></Figure>
          <Figure label={t.report.principal_owed}><Money amount={data.principal_owed} /></Figure>
        </dl>
      </Card>
      <Card title={t.report.fee_income} note={t.reportNote.fee_income}>
        <Money amount={data.fee_income} className={big} />
        <dl className="mt-3 grid grid-cols-2 gap-3">
          <Figure label={t.kind.origination_fee}><Money amount={data.origination_fees} /></Figure>
          <Figure label={t.kind.servicing_fee}><Money amount={data.servicing_fees} /></Figure>
        </dl>
      </Card>
    </div>
  )
}

export function Overview() {
  const { t } = useI18n()
  const reports = useReports()
  const waiting = useVerifications('?status=pending')
  return (
    <>
      <Title>{t.nav.overview}</Title>
      {waiting.data && (
        <p className="card mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 p-5">
          <Icon name="shield" className="size-5 text-accent" />
          <span className="min-w-0 flex-1">{t.checksWaiting}: <bdi dir="ltr" className="font-semibold">{waiting.data.count}</bdi></span>
          <Link to="/admin/verifications" className={textLink}>{t.nav.verifications}</Link>
        </p>
      )}
      <Loaded query={reports}>
        {(data) => (
          <>
            <div className="mb-4">
              <Card title={t.ledgerHealth} note={t.ledgerNote}>
                {data.problems.length === 0 ? (
                  <p className="flex items-center gap-2 font-semibold text-accent"><Icon name="check" />{t.inOrder}</p>
                ) : (
                  <Alert>
                    <span className="font-semibold">{t.ledgerProblems}</span>
                    {/* The checks word these, in English, as the check_ledger command prints them. */}
                    {data.problems.map((problem) => <bdi key={problem} dir="ltr" className="block">{problem}</bdi>)}
                  </Alert>
                )}
              </Card>
            </div>
            <Figures data={data} />
            <h2 className="mt-8 mb-3 text-lg font-semibold">{t.byStatus}</h2>
            <ul className="card grid grid-cols-2 gap-1 p-2 sm:grid-cols-3">
              {Object.entries(data.statuses).map(([status, count]) => (
                <li key={status}>
                  <Link to={`/admin/loans?status=${status}`} className="flex min-h-11 items-center justify-between gap-2 rounded-xl px-3 hover:bg-soft">
                    <span className="text-sm">{t.status[status as keyof typeof t.status]}</span>
                    <bdi dir="ltr" className="font-semibold">{count}</bdi>
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}
      </Loaded>
    </>
  )
}
