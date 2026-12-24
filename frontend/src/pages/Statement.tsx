import type { FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { useStatement, type Row } from '../api/wallet'
import { dateTime, useI18n } from '../i18n'
import { Button, Empty, Field, Icon, Loaded, Money, Pager, Title } from '../ui'

const columns = 'md:grid md:grid-cols-[minmax(0,1.6fr)_minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)] md:items-center md:gap-4'

/** One list for both widths: stacked rows on a phone, columns from a tablet up. */
export function Rows({ rows }: { rows: Row[] }) {
  const { t } = useI18n()
  return (
    <div className="card overflow-hidden">
      <div aria-hidden className={`hidden border-b border-line px-5 py-3 text-xs font-semibold text-muted ${columns}`}>
        <span>{t.type}</span>
        <span>{t.date}</span>
        <span className="text-end">{t.amount}</span>
        <span className="text-end">{t.after}</span>
      </div>
      <ul className="divide-y divide-line">
        {rows.map((row) => (
          <li key={row.id} className={`grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 px-4 py-3 md:px-5 ${columns}`}>
            <span className="flex items-center gap-3 max-md:contents">
              <span className={`row-span-2 rounded-full p-2 ${row.amount.startsWith('-') ? 'bg-soft text-muted' : 'bg-accent/12 text-accent'}`}>
                <Icon name={row.amount.startsWith('-') ? 'out' : 'in'} className="size-4" />
              </span>
              <span className="text-sm font-semibold">{t.kind[row.kind]}</span>
            </span>
            <time dateTime={row.created_at} className="text-xs text-muted max-md:col-start-2 max-md:row-start-2 md:text-sm">{dateTime(row.created_at)}</time>
            <span className={`text-end font-semibold max-md:col-start-3 max-md:row-start-1 ${row.amount.startsWith('-') ? '' : 'text-accent'}`}>
              <Money amount={row.amount} signed />
            </span>
            <span className="text-xs text-muted max-md:col-start-3 max-md:row-start-2 md:text-end md:text-sm">
              <span className="sr-only">{t.after} </span>
              <Money amount={row.balance} />
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function Statement() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const query = params.size ? `?${params}` : ''
  const statement = useStatement(query)
  const csv = new URLSearchParams(params)
  csv.delete('page')
  csv.set('download', 'csv')

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setParams([...new FormData(event.currentTarget)].filter(([, value]) => value !== '') as [string, string][])
  }

  return (
    <>
      <Title
        action={
          <>
            <Button className="no-print max-sm:hidden" onClick={() => window.print()}>{t.print}</Button>
            <a className="no-print inline-flex min-h-11 items-center gap-2 rounded-xl border border-line bg-surface px-4 text-sm font-semibold hover:border-muted hover:bg-soft" href={`/api/v1/wallet/statement?${csv}`} download>
              <Icon name="in" className="size-4" />{t.csv}
            </a>
          </>
        }
      >
        {t.nav.statement}
      </Title>
      <form key={query} onSubmit={filter} className="card no-print mb-5 grid grid-cols-2 items-end gap-3 p-4 sm:flex sm:flex-wrap [&_input]:min-w-0 max-sm:[&_input]:px-2 max-sm:[&_input]:text-sm">
        <Field label={t.from} name="from" type="date" defaultValue={params.get('from') ?? ''} />
        <Field label={t.to} name="to" type="date" defaultValue={params.get('to') ?? ''} />
        <Button type="submit" className="min-h-12">{t.show}</Button>
        {params.size > 0 && <Button look="ghost" className="min-h-12" onClick={() => setParams({})}>{t.clear}</Button>}
      </form>
      <Loaded query={statement}>
        {(data) =>
          data.count ? (
            <>
              <Rows rows={data.results} />
              <Pager count={data.count} />
            </>
          ) : (
            <Empty>{t.noRows}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
