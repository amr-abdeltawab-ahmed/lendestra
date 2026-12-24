import { useSearchParams } from 'react-router'
import { useMarket } from '../api/loans'
import { useI18n } from '../i18n'
import { LoanCard } from '../loanui'
import { Empty, Loaded, Pager, Select, Title } from '../ui'

export function Market() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const loans = useMarket(params.size ? `?${params}` : '')
  const set = (name: string, value: string) =>
    setParams((previous) => {
      previous.delete('page')
      if (value) previous.set(name, value)
      else previous.delete(name)
      return previous
    })
  return (
    <>
      <Title>{t.nav.market}</Title>
      <div className="card mb-5 grid grid-cols-2 gap-3 p-4 sm:max-w-md">
        <Select label={t.grade} value={params.get('grade') ?? ''} onChange={(e) => set('grade', e.target.value)}>
          <option value="">{t.all}</option>
          {['A', 'B', 'C', 'D', 'E'].map((grade) => <option key={grade}>{grade}</option>)}
        </Select>
        <Select label={t.term} value={params.get('term_months') ?? ''} onChange={(e) => set('term_months', e.target.value)}>
          <option value="">{t.all}</option>
          {[3, 6, 12, 24, 36, 48, 60].map((months) => <option key={months} value={months}>{t.months(months)}</option>)}
        </Select>
      </div>
      <Loaded query={loans}>
        {(page) =>
          page.count ? (
            <>
              <ul className="grid grid-cols-1 gap-4 md:grid-cols-2">{page.results.map((loan) => <LoanCard key={loan.id} loan={loan} />)}</ul>
              <Pager count={page.count} />
            </>
          ) : (
            <Empty>{t.noListings}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
