import type { UseQueryResult } from '@tanstack/react-query'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState, useSyncExternalStore, type ComponentProps, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { ApiError } from './api/client'
import { money, useI18n } from './i18n'

const looks = {
  primary: 'bg-accent text-on-accent shadow-sm hover:brightness-110',
  plain: 'border border-line bg-surface hover:border-muted hover:bg-soft',
  ghost: 'text-muted hover:bg-soft hover:text-ink',
  onNavy: 'border border-white/30 text-white hover:border-white hover:bg-white/10',
}
type Look = keyof typeof looks
const button = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold whitespace-nowrap motion-safe:transition motion-safe:active:scale-[0.98]'
export const textLink = 'font-semibold text-accent underline-offset-4 hover:underline'

export function Button({ look = 'plain', className = '', ...props }: ComponentProps<'button'> & { look?: Look }) {
  return <button type="button" className={`${button} cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 ${looks[look]} ${className}`} {...props} />
}

export function ButtonLink({ look = 'plain', className = '', ...props }: ComponentProps<typeof Link> & { look?: Look }) {
  return <Link className={`${button} ${looks[look]} ${className}`} {...props} />
}

const icons = {
  wallet: 'M4 7a2 2 0 0 1 2-2h11v4M4 7v10a2 2 0 0 0 2 2h13a1 1 0 0 0 1-1V9H6a2 2 0 0 1-2-2zM16 14h.01',
  list: 'M9 7h10M9 12h10M9 17h10M5 7h.01M5 12h.01M5 17h.01',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM5 20a7 7 0 0 1 14 0',
  logout: 'M10 5H5v14h5M15 8l4 4-4 4M19 12H9',
  in: 'M12 4v11M7 10l5 5 5-5M5 20h14',
  out: 'M12 15V4M7 9l5-5 5 5M5 20h14',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  alert: 'M12 4l9 16H3zM12 10v4M12 17h.01',
  close: 'M6 6l12 12M18 6L6 18',
  pie: 'M11 4a8 8 0 1 0 9 9h-9zM15 3.5V9h5.5A7 7 0 0 0 15 3.5z',
  book: 'M6 4h13v16H6a2 2 0 0 1 0-4h13M4 18V6a2 2 0 0 1 2-2M9 8h6',
  repeat: 'M5 11a7 7 0 0 1 12-4l2 2M19 4v5h-5M19 13a7 7 0 0 1-12 4l-2-2M5 20v-5h5',
  home: 'M4 11l8-7 8 7v9h-5v-6H9v6H4z',
  market: 'M4 5h7v6H4zM13 5h7v6h-7zM4 13h7v6H4zM13 13h7v6h-7z',
  shield: 'M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6zM9 12l2 2 4-4',
}
export type IconName = keyof typeof icons

export function Icon({ name, className = 'size-5' }: { name: IconName; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" className={`shrink-0 ${name === 'logout' ? 'rtl:-scale-x-100' : ''} ${className}`}>
      <path d={icons[name]} />
    </svg>
  )
}

export function Logo() {
  return (
    <span className="inline-flex items-center gap-2 text-lg font-semibold">
      <img src="/icon.svg" alt="" className="size-8" />
      <bdi dir="ltr">Lendestra</bdi>
    </span>
  )
}

export function LanguageSwitch({ onSwitch, className = '' }: { onSwitch: () => void; className?: string }) {
  const { t, locale } = useI18n()
  return <Button look="ghost" lang={locale === 'en' ? 'ar' : 'en'} className={className} onClick={onSwitch}>{t.language}</Button>
}

/** Whatever pretends to move money says that it pretends. */
export function SimulatedTag({ className = '' }: { className?: string }) {
  const { t } = useI18n()
  return (
    <span title={t.simulatedNote} className={`inline-flex items-center gap-1.5 rounded-full border border-dashed border-warn/60 px-2.5 py-0.5 text-xs font-semibold text-warn ${className}`}>
      {t.simulated}
    </span>
  )
}

export function Money({ amount, signed, className = '' }: { amount: string; signed?: boolean; className?: string }) {
  return <bdi dir="ltr" className={className}>{money(amount, signed)}</bdi>
}

const shades = ['bg-accent', 'bg-accent/75', 'bg-accent/55', 'bg-accent/40']

/**
 * A whole split into shares, filled from the start edge. The sizes only draw the picture, so plain
 * numbers are fine here; every figure shown in text comes from the server as it is.
 */
export function FundingBar({ shares, total, label, className = '' }: { shares: number[]; total: number; label: string; className?: string }) {
  const rest = Math.max(total - shares.reduce((sum, share) => sum + share, 0), 0)
  return (
    <div role={label ? 'img' : undefined} aria-label={label || undefined} aria-hidden={!label || undefined} className={`flex h-3 gap-0.5 overflow-hidden rounded-full bg-current/12 ${className}`}>
      <div className="flex gap-0.5 motion-safe:animate-fill" style={{ flexGrow: total - rest, flexBasis: 0 }}>
        {shares.map((share, i) => <span key={i} className={shades[i % shades.length]} style={{ flexGrow: share, flexBasis: 0 }} />)}
      </div>
      <div style={{ flexGrow: rest, flexBasis: 0 }} />
    </div>
  )
}

export function Field({ label, hint, error, type, ...props }: ComponentProps<'input'> & { label: string; hint?: string; error?: string }) {
  const { t } = useI18n()
  const id = useId()
  const [shown, setShown] = useState(false)
  const note = error ?? hint
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-semibold">{label}</label>
      <input
        id={id}
        type={shown ? 'text' : type}
        aria-invalid={error !== undefined}
        aria-describedby={note && `${id}-note`}
        className="mt-1.5 min-h-12 w-full rounded-xl border border-line bg-surface px-3 text-start hover:border-muted aria-invalid:border-bad motion-safe:transition-colors"
        {...props}
      />
      {note && <p id={`${id}-note`} className={`mt-1.5 text-sm ${error ? 'text-bad' : 'text-muted'}`}>{note}</p>}
      {type === 'password' && (
        <label className="mt-1 flex min-h-9 cursor-pointer items-center gap-2 text-sm text-muted">
          <input type="checkbox" className="size-4 accent-accent" checked={shown} onChange={(e) => setShown(e.target.checked)} />
          {t.showPassword}
        </label>
      )}
    </div>
  )
}

/** The server words its own errors in the person's language; without an answer we say what we know. */
export function errorText(error: unknown, t: ReturnType<typeof useI18n>['t']) {
  if (!error) return undefined
  if (error instanceof ApiError && error.status === 0) return t.offline
  return (error instanceof ApiError && error.message) || t.failed
}

/** A list field words a bad item as `{"0": [...]}` instead of a list. */
export function fieldError(error: unknown, name: string) {
  const found = error instanceof ApiError ? error.fields[name] : undefined
  return found && Object.values(found).flat().join(' ')
}

/** A money request without a readable answer may or may not have happened. */
export function moneyError(error: unknown, t: ReturnType<typeof useI18n>['t']) {
  if (error instanceof ApiError && (error.status === 0 || error.status >= 500)) return t.unknownOutcome
  return fieldError(error, 'amount') ?? errorText(error, t)
}

export function Alert({ children }: { children?: ReactNode }) {
  if (!children) return null
  return (
    <p role="alert" className="flex items-start gap-2 rounded-xl border border-bad/30 bg-bad/10 px-3 py-2.5 text-sm text-bad">
      <Icon name="alert" /><span className="min-w-0">{children}</span>
    </p>
  )
}

export function Loaded<T>({ query, children }: { query: UseQueryResult<T>; children: (data: T) => ReactNode }) {
  const { t } = useI18n()
  if (query.data !== undefined) return children(query.data)
  if (query.error) {
    return (
      <div className="space-y-3">
        <Alert>{errorText(query.error, t)}</Alert>
        <Button onClick={() => void query.refetch()}>{t.retry}</Button>
      </div>
    )
  }
  return (
    <div role="status" className="space-y-3">
      <span className="sr-only">{t.loading}</span>
      {['h-40', 'h-16', 'h-16'].map((height, i) => <div key={i} className={`rounded-2xl bg-soft motion-safe:animate-pulse ${height}`} />)}
    </div>
  )
}

export function Empty({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center px-6 py-12 text-center">
      <FundingBar shares={[]} total={1} label="" className="mb-5 w-32 text-muted" />
      <p className="max-w-sm text-muted">{children}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function Title({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-center gap-3">
      <h1 className="text-2xl font-semibold sm:text-3xl">{children}</h1>
      <div className="ms-auto flex flex-wrap gap-2 empty:hidden">{action}</div>
    </div>
  )
}

export function Dialog({ title, onClose, children }: { title: ReactNode; onClose: () => void; children: ReactNode }) {
  const { t } = useI18n()
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    if (!ref.current?.open) ref.current?.showModal()
  }, [])
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby={id} className="m-auto w-[min(28rem,calc(100%-1.5rem))] rounded-2xl border border-line bg-surface p-5 text-ink shadow-2xl backdrop:bg-black/55 motion-safe:open:animate-enter sm:p-6">
      <div className="mb-4 flex items-center gap-3">
        <h2 id={id} className="me-auto flex flex-wrap items-center gap-2 text-xl font-semibold">{title}</h2>
        <Button look="ghost" className="w-11 px-0" aria-label={t.close} onClick={onClose}><Icon name="close" /></Button>
      </div>
      {children}
    </dialog>
  )
}

let message = ''
let timer: number | undefined
const listeners = new Set<() => void>()
const show = (text: string) => {
  message = text
  listeners.forEach((listener) => listener())
}

/** Says that something was done, for a few seconds. Problems stay on the page, as alerts. */
export function toast(text: string) {
  clearTimeout(timer)
  show(text)
  timer = window.setTimeout(() => show(''), 4000)
}

export function Toaster() {
  const shown = useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => void listeners.delete(listener)
    },
    () => message,
  )
  return (
    <div role="status" className="pointer-events-none fixed inset-x-4 bottom-24 z-20 flex justify-center lg:bottom-6">
      {shown && (
        <p className="card flex items-center gap-2 px-4 py-3 text-sm font-semibold shadow-lg motion-safe:animate-enter">
          <Icon name="check" className="size-5 text-accent" />{shown}
        </p>
      )}
    </div>
  )
}

/** Asks before doing something that cannot be taken back, and reports how it went. */
export function Confirm({ title, run, done, onClose, children }: { title: string; run: () => Promise<unknown>; done: string; onClose: () => void; children: ReactNode }) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const action = useMutation({
    mutationFn: run,
    onSuccess: () => {
      toast(done)
      onClose()
    },
    onSettled: () => queryClient.invalidateQueries(),
  })
  return (
    <Dialog title={<>{title}<SimulatedTag /></>} onClose={onClose}>
      <div className="space-y-4">
        <Alert>{moneyError(action.error, t)}</Alert>
        {children}
        <div className="flex gap-3">
          <Button onClick={onClose} disabled={action.isPending}>{t.back}</Button>
          <Button look="primary" className="grow" disabled={action.isPending} onClick={() => action.mutate()}>
            {action.isPending ? t.working : t.confirm}
          </Button>
        </div>
      </div>
    </Dialog>
  )
}

export function Select({ label, children, ...props }: ComponentProps<'select'> & { label: string }) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-semibold">{label}</label>
      <select id={id} className="mt-1.5 min-h-12 w-full rounded-xl border border-line bg-surface px-3 hover:border-muted" {...props}>{children}</select>
    </div>
  )
}

export const PAGE_SIZE = 20

/** The page number lives in the address, so Back and reload keep it. */
export function Pager({ count }: { count: number }) {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const page = Number(params.get('page')) || 1
  const pages = Math.ceil(count / PAGE_SIZE)
  if (pages <= 1) return null
  const go = (to: number) =>
    setParams((previous) => {
      previous.set('page', String(to))
      return previous
    })
  return (
    <div className="no-print mt-5 flex items-center justify-center gap-4">
      <Button disabled={page <= 1} onClick={() => go(page - 1)}>{t.previous}</Button>
      <span className="text-sm">{t.pageOf(page, pages)}</span>
      <Button disabled={page >= pages} onClick={() => go(page + 1)}>{t.next}</Button>
    </div>
  )
}
