import '@fontsource-variable/alexandria'
import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode, useEffect, useRef, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes, useLocation, useSearchParams } from 'react-router'
import { signOut, useUser, type Role, type User } from './api/auth'
import { ApiError } from './api/client'
import { setLocale, useI18n } from './i18n'
import './index.css'
import { Account } from './pages/Account'
import { Ledger } from './pages/admin/Ledger'
import { Loans } from './pages/admin/Loans'
import { Overview } from './pages/admin/Overview'
import { Verifications } from './pages/admin/Verifications'
import { Apply } from './pages/Apply'
import { AutoInvest } from './pages/AutoInvest'
import { Dashboard } from './pages/Dashboard'
import { Fund } from './pages/Fund'
import { Identity } from './pages/Identity'
import { Loan } from './pages/Loan'
import { Market } from './pages/Market'
import { NotFound } from './pages/NotFound'
import { Portfolio } from './pages/Portfolio'
import { Register } from './pages/Register'
import { Repay } from './pages/Repay'
import { SignIn } from './pages/SignIn'
import { Statement } from './pages/Statement'
import { Wallet } from './pages/Wallet'
import { Alert, Button, Icon, LanguageSwitch, Logo, SimulatedTag, Toaster, errorText, textLink, type IconName } from './ui'

const members: Role[] = ['borrower', 'lender']

type Label = 'dashboard' | 'portfolio' | 'market' | 'autoInvest' | 'overview' | 'verifications' | 'loans' | 'ledger' | 'wallet' | 'statement' | 'account'

/** `nav` puts a page in the side and bottom bars of the roles that may open it. */
const pages: { path: string; roles: Role[]; page: ReactNode; nav?: [Label, IconName] }[] = [
  { path: '/dashboard', roles: ['borrower'], page: <Dashboard />, nav: ['dashboard', 'home'] },
  { path: '/portfolio', roles: ['lender'], page: <Portfolio />, nav: ['portfolio', 'pie'] },
  { path: '/market', roles: ['lender'], page: <Market />, nav: ['market', 'market'] },
  { path: '/auto-invest', roles: ['lender'], page: <AutoInvest />, nav: ['autoInvest', 'repeat'] },
  { path: '/admin', roles: ['staff'], page: <Overview />, nav: ['overview', 'home'] },
  { path: '/admin/loans', roles: ['staff'], page: <Loans />, nav: ['loans', 'list'] },
  { path: '/admin/ledger', roles: ['staff'], page: <Ledger />, nav: ['ledger', 'book'] },
  { path: '/admin/verifications', roles: ['staff'], page: <Verifications />, nav: ['verifications', 'shield'] },
  { path: '/apply', roles: ['borrower'], page: <Apply /> },
  { path: '/loans/:id', roles: [...members, 'staff'], page: <Loan /> },
  { path: '/loans/:id/fund', roles: ['lender'], page: <Fund /> },
  { path: '/loans/:id/repay', roles: ['borrower'], page: <Repay /> },
  { path: '/identity', roles: members, page: <Identity /> },
  { path: '/wallet', roles: members, page: <Wallet />, nav: ['wallet', 'wallet'] },
  { path: '/wallet/statement', roles: members, page: <Statement />, nav: ['statement', 'list'] },
  { path: '/account', roles: [...members, 'staff'], page: <Account />, nav: ['account', 'user'] },
]

const homes = { borrower: '/dashboard', lender: '/portfolio', staff: '/admin' }
const home = (user: User) => homes[user.role]

/** Shown to a borrower or lender until their identity is approved. */
function IdentityNotice({ user }: { user: User }) {
  const { t } = useI18n()
  const { pathname } = useLocation()
  if (user.role === 'staff' || user.identity_status === 'approved' || pathname === '/identity') return null
  return (
    <p className="mb-5 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-2xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm">
      <Icon name="shield" className="size-5 text-warn" />
      <span className="min-w-0 flex-1">{user.identity_status === 'pending' ? t.identityNote.pending : t.identityNeeded}</span>
      <Link to="/identity" className={textLink}>{t.identity}</Link>
    </p>
  )
}

/** Signed-in pages. The server decides what each role may do; a page a role may not see is "not found". */
function Private({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { data: user } = useUser()
  const { pathname } = useLocation()
  if (!user) return <Navigate to={`/signin?next=${encodeURIComponent(pathname)}`} replace />
  return <Shell user={user}>{roles.includes(user.role) ? children : <NotFound />}</Shell>
}

/** Sign-in and register. Once signed in, go on to where the person was heading. */
function Guest({ children }: { children: ReactNode }) {
  const { data: user } = useUser()
  const [params] = useSearchParams()
  if (!user) return children
  const next = params.get('next') ?? ''
  return <Navigate to={/^\/(?![/\\])/.test(next) ? next : home(user)} replace />
}

function Shell({ user, children }: { user: User; children: ReactNode }) {
  const { t, locale } = useI18n()
  const links = pages.flatMap(({ path, roles, nav }) => (nav && roles.includes(user.role) ? [{ path, label: nav[0], icon: nav[1] }] : []))
  // Five fit in a phone's bar: a lender reaches the statement from the wallet there.
  const bar = links.filter((link) => !(user.role === 'lender' && link.label === 'statement'))
  const change = () => setLocale(locale === 'en' ? 'ar' : 'en')
  // A full load, so that nothing of this person stays in memory.
  const leave = () => signOut().finally(() => {
    sessionStorage.clear()
    location.assign('/signin')
  })
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:z-30 focus:bg-surface focus:p-3">{t.skip}</a>
      <aside className="sticky top-0 hidden h-dvh flex-col gap-1 bg-navy p-4 text-white lg:flex">
        <div className="px-2 py-2"><Logo /></div>
        <nav aria-label={t.mainNav} className="mt-6 space-y-1">
          {links.map(({ path, label, icon }) => (
            <NavLink key={path} to={path} end className={({ isActive }) => `flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold ${isActive ? 'bg-white/14 text-white' : 'text-white/70 hover:bg-white/8 hover:text-white'}`}>
              <Icon name={icon} />{t.nav[label]}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-3 border-t border-white/15 pt-4">
          <div className="px-2">
            <p className="truncate text-sm font-semibold"><bdi>{user.name}</bdi></p>
            <p className="text-xs text-white/65">{t.role[user.role]}</p>
          </div>
          <div className="flex gap-1 [&_button]:text-white/80 [&_button:hover]:bg-white/10 [&_button:hover]:text-white">
            <LanguageSwitch onSwitch={change} />
            <Button look="ghost" className="ms-auto" onClick={() => void leave()}><Icon name="logout" />{t.signOut}</Button>
          </div>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="sticky top-0 z-10 flex items-center gap-1 border-b border-line bg-surface/92 px-4 py-2 backdrop-blur lg:hidden">
          <span className="me-auto"><Logo /></span>
          <LanguageSwitch onSwitch={change} className="px-3" />
          <Button look="ghost" className="w-11 px-0" aria-label={t.signOut} onClick={() => void leave()}><Icon name="logout" /></Button>
        </header>
        <main id="content" className="mx-auto w-full max-w-4xl px-4 pt-5 pb-28 sm:px-8 lg:py-10">
          <SimulatedTag className="mb-3" />
          <IdentityNotice user={user} />
          {children}
        </main>
      </div>
      <nav aria-label={t.mainNav} className="fixed inset-x-0 bottom-0 z-10 grid auto-cols-fr grid-flow-col border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] lg:hidden">
        {bar.map(({ path, label, icon }) => (
          <NavLink key={path} to={path} end className={({ isActive }) => `flex min-h-16 flex-col items-center justify-center gap-1 text-center text-xs leading-tight font-semibold ${isActive ? 'text-accent' : 'text-muted'}`}>
            <Icon name={icon} />{t.nav[label]}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}

function App() {
  const { t, locale } = useI18n()
  const { data: user, isPending, error } = useUser()
  // Signed out, or another tab signed in as someone else: nothing of the old person is kept.
  const seen = useRef(user?.id)
  useEffect(() => {
    if (user === null || (user && seen.current && seen.current !== user.id)) forget()
    seen.current = user?.id ?? seen.current
  }, [user])
  if (isPending) return null
  if (error && user === undefined) return <div className="p-6"><Alert>{errorText(error, t)}</Alert></div>
  return (
    // Keyed by language, so that messages the server worded do not linger in the other one.
    <Routes key={locale}>
      <Route path="/" element={user ? <Navigate to={home(user)} replace /> : <Navigate to="/signin" replace />} />
      <Route path="/signin" element={<Guest><SignIn /></Guest>} />
      <Route path="/register" element={<Guest><Register /></Guest>} />
      {pages.map(({ path, roles, page }) => <Route key={path} path={path} element={<Private roles={roles}>{page}</Private>} />)}
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}

const forget = () => client.removeQueries({ predicate: (query) => query.queryKey[0] !== 'session' })

// A session that ended sends the person to sign in again.
const signedOut = (error: Error) => {
  if (error instanceof ApiError && error.code === 'not_authenticated') {
    forget()
    client.setQueryData(['session'], null)
  }
}

const client: QueryClient = new QueryClient({
  queryCache: new QueryCache({ onError: signedOut }),
  mutationCache: new MutationCache({ onError: signedOut }),
  defaultOptions: {
    queries: { retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500) },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <App />
        <Toaster />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
