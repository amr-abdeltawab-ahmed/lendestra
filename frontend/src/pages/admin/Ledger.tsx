import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useEntries, type Entry } from '../../api/admin'
import { dateTime, useI18n } from '../../i18n'
import { Button, Empty, Field, Icon, Loaded, Money, Pager, Select, Title, textLink } from '../../ui'

/** One entry and its sides: money into an account (+) and out of one (-). */
function Card({ entry, only }: { entry: Entry; only: (user: number) => void }) {
  const { t } = useI18n()
  return (
    <li className="card p-4 sm:px-5">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h2 className="font-semibold">{t.kind[entry.kind]}</h2>
        <span className="text-xs text-muted">{t.entry} <bdi dir="ltr">#{entry.id}</bdi></span>
        {entry.loan && <Link to={`/loans/${entry.loan}`} className={`text-sm ${textLink}`}>{t.loan} <bdi dir="ltr">#{entry.loan}</bdi></Link>}
        <time dateTime={entry.created_at} className="ms-auto text-xs text-muted">{dateTime(entry.created_at)}</time>
      </div>
      <ul className="mt-2 divide-y divide-line">
        {entry.postings.map(({ account, user, name, amount }) => {
          const out = amount.startsWith('-')
          return (
            <li key={`${account}-${user}`} className="flex min-h-11 items-center gap-3 py-1 text-sm">
              <Icon name={out ? 'out' : 'in'} className={`size-4 ${out ? 'text-muted' : 'text-accent'}`} />
              <span className="min-w-0 flex-1 break-words">
                {user && <button type="button" className={`me-2 cursor-pointer py-2 text-start ${textLink}`} onClick={() => only(user)}><bdi>{name}</bdi></button>}
                <span className="text-muted">{t.accountKind[account]}</span>
              </span>
              <Money amount={amount} signed className={`font-semibold ${out ? '' : 'text-accent'}`} />
            </li>
          )
        })}
      </ul>
    </li>
  )
}

export function Ledger() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const query = params.size ? `?${params}` : ''
  const entries = useEntries(query)
  const user = params.get('user')
  const holder = entries.data?.results.flatMap((entry) => entry.postings).find((p) => String(p.user) === user)?.name

  const set = (change: (next: URLSearchParams) => void) =>
    setParams((previous) => {
      previous.delete('page')
      change(previous)
      return previous
    })

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setParams([...new FormData(event.currentTarget)].filter(([, value]) => value !== '') as [string, string][])
  }

  return (
    <>
      <Title>{t.nav.ledger}</Title>
      <form key={query} onSubmit={filter} className="card mb-5 grid grid-cols-2 items-end gap-3 p-4 sm:flex sm:flex-wrap [&_input]:min-w-0 max-sm:[&_input]:px-2 max-sm:[&_input]:text-sm">
        <div className="col-span-2">
          <Select label={t.type} name="kind" defaultValue={params.get('kind') ?? ''}>
            <option value="">{t.all}</option>
            {Object.entries(t.kind).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>
        </div>
        <Field label={t.from} name="from" type="date" defaultValue={params.get('from') ?? ''} />
        <Field label={t.to} name="to" type="date" defaultValue={params.get('to') ?? ''} />
        {user && <input type="hidden" name="user" value={user} />}
        <Button type="submit" className="min-h-12">{t.show}</Button>
        {params.size > 0 && <Button look="ghost" className="min-h-12" onClick={() => setParams({})}>{t.clear}</Button>}
      </form>
      {user && (
        <p className="mb-4 flex flex-wrap items-center gap-2 text-sm">
          {t.onlyUser} <bdi className="font-semibold">{holder ?? `#${user}`}</bdi>
          <Button look="ghost" className="w-11 px-0" aria-label={t.clear} onClick={() => set((next) => next.delete('user'))}><Icon name="close" /></Button>
        </p>
      )}
      <Loaded query={entries}>
        {(page) =>
          page.count ? (
            <>
              <ul className="space-y-3">
                {page.results.map((entry) => <Card key={entry.id} entry={entry} only={(id) => set((next) => next.set('user', String(id)))} />)}
              </ul>
              <Pager count={page.count} />
            </>
          ) : (
            <Empty>{params.size > 0 ? t.noEntryMatches : t.noEntries}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
