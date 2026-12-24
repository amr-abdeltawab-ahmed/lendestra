import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { submitVerification, useVerification } from '../api/me'
import { useI18n } from '../i18n'
import { Alert, Button, Field, Icon, Loaded, SimulatedTag, Title, errorText, fieldError } from '../ui'

export function Identity() {
  const { t } = useI18n()
  const verification = useVerification()
  const queryClient = useQueryClient()
  const send = useMutation({ mutationFn: submitVerification, onSuccess: () => queryClient.invalidateQueries() })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    send.mutate(Object.fromEntries(new FormData(event.currentTarget)))
  }

  return (
    <>
      <Title>{t.identity}</Title>
      <Loaded query={verification}>
        {(data) =>
          data.status === 'pending' || data.status === 'approved' ? (
            <div className="card flex items-start gap-4 p-5 sm:p-6">
              <span className="rounded-full bg-accent/12 p-3 text-accent"><Icon name={data.status === 'approved' ? 'check' : 'shield'} className="size-6" /></span>
              <div>
                <h2 className="font-semibold">{t.identityStatus[data.status]}</h2>
                <p className="mt-1 text-sm text-muted">{t.identityNote[data.status]}</p>
              </div>
            </div>
          ) : (
            <form onSubmit={submit} className="card max-w-lg space-y-4 p-5 sm:p-6">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm text-muted">{t.identityNote.none}</p>
                <SimulatedTag />
              </div>
              {data.status === 'rejected' && <Alert>{t.identityStatus.rejected}: <bdi>{data.reason}</bdi></Alert>}
              <Alert>{errorText(send.error, t)}</Alert>
              <Field label={t.legalName} name="legal_name" required maxLength={100} dir="auto" defaultValue={data.legal_name} error={fieldError(send.error, 'legal_name')} />
              <Field label={t.birthDate} name="date_of_birth" type="date" required defaultValue={data.date_of_birth ?? ''} error={fieldError(send.error, 'date_of_birth')} />
              <Field label={t.country} name="country" required maxLength={60} dir="auto" defaultValue={data.country} error={fieldError(send.error, 'country')} />
              <Button type="submit" look="primary" disabled={send.isPending}>{t.sendForReview}</Button>
            </form>
          )
        }
      </Loaded>
    </>
  )
}
