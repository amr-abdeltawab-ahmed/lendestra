import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { register, type Registration } from '../api/auth'
import { useI18n } from '../i18n'
import { Alert, Button, Field, errorText, fieldError, textLink } from '../ui'
import { Welcome } from './SignIn'

export function Register() {
  const { t } = useI18n()
  const { search } = useLocation()
  const queryClient = useQueryClient()
  const create = useMutation({ mutationFn: register, onSuccess: (user) => queryClient.setQueryData(['session'], user) })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    create.mutate(Object.fromEntries(new FormData(event.currentTarget)) as unknown as Registration)
  }

  const roles = [
    ['borrower', t.borrow, t.borrowNote],
    ['lender', t.lend, t.lendNote],
  ]
  return (
    <Welcome title={t.join}>
      <form onSubmit={submit} className="space-y-4">
        <Alert>{errorText(create.error, t)}</Alert>
        <fieldset>
          <legend className="mb-1.5 text-sm font-semibold">{t.joinAs}</legend>
          <div className="grid grid-cols-2 gap-3">
            {roles.map(([value, label, note]) => (
              <label key={value} className="card cursor-pointer p-3 has-checked:border-accent has-checked:bg-accent/8 has-focus-visible:outline-2 has-focus-visible:outline-accent">
                <span className="flex items-center gap-2 font-semibold">
                  <input type="radio" name="role" value={value} required className="size-4 accent-accent" />
                  {label}
                </span>
                <span className="mt-1 block text-xs text-muted">{note}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <Field label={t.name} name="name" autoComplete="name" required maxLength={100} dir="auto" error={fieldError(create.error, 'name')} />
        <Field label={t.email} name="email" type="email" autoComplete="username" required dir="ltr" error={fieldError(create.error, 'email')} />
        <Field label={t.password} name="password" type="password" autoComplete="new-password" required dir="ltr" hint={t.passwordHint} error={fieldError(create.error, 'password')} />
        <Button type="submit" look="primary" className="w-full" disabled={create.isPending}>{t.createAccount}</Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        {t.haveAccount} <Link to={`/signin${search}`} className={textLink}>{t.signIn}</Link>
      </p>
    </Welcome>
  )
}
