import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { FormEvent, ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import { signIn } from '../api/auth'
import { setLocale, useI18n } from '../i18n'
import { Alert, Button, Field, FundingBar, LanguageSwitch, Logo, Money, SimulatedTag, errorText, textLink } from '../ui'

/** The frame of the pages for people who are not signed in: an example loan beside the form. */
export function Welcome({ title, children }: { title: string; children: ReactNode }) {
  const { t, locale } = useI18n()
  return (
    <div className="flex min-h-dvh flex-col lg:grid lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      <aside className="flex flex-col gap-8 bg-navy px-5 py-6 text-white sm:px-10 lg:p-14">
        <div className="flex items-center gap-2">
          <span className="me-auto"><Logo /></span>
          <span className="[&_button]:text-white/80 [&_button:hover]:bg-white/10 [&_button:hover]:text-white">
            <LanguageSwitch onSwitch={() => setLocale(locale === 'en' ? 'ar' : 'en')} />
          </span>
        </div>
        <div className="my-auto max-w-lg">
          <p className="text-2xl leading-snug font-semibold text-balance sm:text-4xl lg:text-5xl lg:leading-tight">{t.pitch}</p>
          <p className="mt-4 text-white/70 max-lg:hidden">{t.pitchNote}</p>
          <figure className="mt-6 lg:mt-12">
            <figcaption className="mb-3 flex flex-wrap items-baseline justify-between gap-2 text-sm">
              <span className="text-white/70">{t.example}</span>
              <span><Money amount="4800" className="font-semibold" /> / <Money amount="6000" /> {t.funded}</span>
            </figcaption>
            <FundingBar shares={[2400, 1200, 750, 450]} total={6000} label={`${t.example}: 80% ${t.funded}`} className="h-5 text-white [--accent:#2dd4bf]" />
            <p className="mt-3 flex gap-5 text-xs text-white/70 max-lg:hidden">
              <span className="flex items-center gap-2"><span className="size-2.5 rounded-full bg-[#2dd4bf]" />{t.lenderShare}</span>
              <span className="flex items-center gap-2"><span className="size-2.5 rounded-full bg-white/20" />{t.open}</span>
            </p>
          </figure>
        </div>
      </aside>
      <main className="flex flex-1 items-start justify-center px-5 py-8 sm:items-center">
        <div className="w-full max-w-sm">
          <SimulatedTag />
          <h1 className="mt-3 mb-6 text-2xl font-semibold sm:text-3xl">{title}</h1>
          {children}
        </div>
      </main>
    </div>
  )
}

export function SignIn() {
  const { t } = useI18n()
  const { search } = useLocation()
  const queryClient = useQueryClient()
  const login = useMutation({ mutationFn: signIn, onSuccess: (user) => queryClient.setQueryData(['session'], user) })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    login.mutate({ email: String(form.get('email')), password: String(form.get('password')) })
  }

  return (
    <Welcome title={t.welcome}>
      <form onSubmit={submit} className="space-y-4">
        <Alert>{errorText(login.error, t)}</Alert>
        <Field label={t.email} name="email" type="email" autoComplete="username" required dir="ltr" />
        <Field label={t.password} name="password" type="password" autoComplete="current-password" required dir="ltr" />
        <Button type="submit" look="primary" className="w-full" disabled={login.isPending}>{t.signIn}</Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        {t.noAccount} <Link to={`/register${search}`} className={textLink}>{t.createAccount}</Link>
      </p>
    </Welcome>
  )
}
