import { useSearchParams } from 'react-router'
import { useCredit, useMyLoans } from '../api/me'
import { useI18n } from '../i18n'
import { Grade, LoanCard, Percent } from '../loanui'
import { ButtonLink, Empty, Loaded, Money, Pager, Title } from '../ui'

export function Dashboard() {
  const { t } = useI18n()
  const [params] = useSearchParams()
  const credit = useCredit()
  const loans = useMyLoans(params.size ? `?${params}` : '')
  return (
    <>
      <Title>{t.nav.dashboard}</Title>
      <Loaded query={credit}>
        {(data) => (
          <section className="flex flex-wrap items-center gap-4 rounded-2xl bg-navy p-5 text-white shadow-lg [--accent:#2dd4bf] [--on-accent:#04211d] sm:p-8">
            {data.declared && <Grade grade={data.grade} className="size-16 text-3xl [--bad:#ff9a92] [--ink:#ffffff] [--warn:#eab95c]" />}
            <div className="min-w-0 flex-1">
              <p className="text-sm text-white/70">{data.declared ? t.canBorrow : t.noFigures}</p>
              {data.declared && (
                <p className="text-3xl font-semibold"><Money amount={data.max_amount} /> <span className="inline-block text-base font-normal text-white/70">{t.interestRate}: <Percent value={data.apr} /></span></p>
              )}
            </div>
            <ButtonLink to="/apply" look="primary" className="max-sm:w-full">{t.applyForLoan}</ButtonLink>
          </section>
        )}
      </Loaded>
      <h2 className="mt-8 mb-3 text-lg font-semibold">{t.myLoans}</h2>
      <Loaded query={loans}>
        {(page) =>
          page.count ? (
            <>
              <ul className="grid grid-cols-1 gap-4 md:grid-cols-2">{page.results.map((loan) => <LoanCard key={loan.id} loan={loan} />)}</ul>
              <Pager count={page.count} />
            </>
          ) : (
            <Empty>{t.noLoans}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
