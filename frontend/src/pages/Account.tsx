import { useMutation } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { changePassword, useUser } from '../api/auth'
import { useI18n } from '../i18n'
import { Alert, Button, Field, Title, errorText, fieldError, toast } from '../ui'

export function Account() {
  const { t } = useI18n()
  const user = useUser().data
  const change = useMutation({ mutationFn: changePassword })
  // The session can end while this page is up; the guard around it then leads to sign-in.
  if (!user) return null

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    change.mutate(
      { old_password: String(values.get('old')), new_password: String(values.get('new')) },
      {
        onSuccess: () => {
          form.reset()
          toast(t.passwordChanged)
        },
      },
    )
  }

  return (
    <>
      <Title>{t.nav.account}</Title>
      <div className="grid items-start gap-5 md:grid-cols-2">
        <section className="card p-5 sm:p-6">
          <h2 className="mb-4 text-lg font-semibold">{t.profile}</h2>
          <dl className="space-y-3 text-sm">
            {[[t.name, <bdi key="n" dir="auto">{user.name}</bdi>], [t.email, <bdi key="e" dir="ltr" className="break-all">{user.email}</bdi>], [t.roleLabel, t.role[user.role]]].map(([label, value]) => (
              <div key={String(label)}>
                <dt className="text-muted">{label}</dt>
                <dd className="font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
        <form onSubmit={submit} className="card space-y-4 p-5 sm:p-6">
          <div>
            <h2 className="text-lg font-semibold">{t.changePassword}</h2>
            <p className="mt-1 text-sm text-muted">{t.passwordNote}</p>
          </div>
          <Alert>{change.error && errorText(change.error, t)}</Alert>
          <Field label={t.oldPassword} name="old" type="password" autoComplete="current-password" required dir="ltr" error={fieldError(change.error, 'old_password')} />
          <Field label={t.newPassword} name="new" type="password" autoComplete="new-password" required dir="ltr" hint={t.passwordHint} error={fieldError(change.error, 'new_password')} />
          <Button type="submit" look="primary" disabled={change.isPending}>{t.changePassword}</Button>
        </form>
      </div>
    </>
  )
}
