import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { decide, useVerifications, type Review } from '../../api/admin'
import { day, useI18n } from '../../i18n'
import { Figure } from '../../loanui'
import { Alert, Button, Dialog, Empty, Field, Loaded, Pager, Title, errorText, toast } from '../../ui'

function Card({ review }: { review: Review }) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const [rejecting, setRejecting] = useState(false)
  const send = useMutation({
    mutationFn: ({ decision, reason }: { decision: 'approved' | 'rejected'; reason?: string }) => decide(review.id, decision, reason),
    onSuccess: () => toast(t.decided),
    onSettled: () => queryClient.invalidateQueries(),
  })

  function reject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    send.mutate({ decision: 'rejected', reason: String(new FormData(event.currentTarget).get('reason')) })
  }

  return (
    <li className="card space-y-4 p-5">
      <div className="min-w-0">
        <p className="font-semibold"><bdi>{review.legal_name}</bdi></p>
        <p className="text-sm break-all text-muted"><bdi dir="ltr">{review.email}</bdi></p>
      </div>
      <dl className="grid grid-cols-3 gap-3 text-sm">
        <Figure label={t.roleLabel}>{t.role[review.role]}</Figure>
        <Figure label={t.birthDate}>{review.date_of_birth && day(review.date_of_birth)}</Figure>
        <Figure label={t.country}><bdi>{review.country}</bdi></Figure>
      </dl>
      <Alert>{errorText(send.error, t)}</Alert>
      {review.status === 'pending' ? (
        <div className="flex gap-3">
          <Button look="primary" className="grow" disabled={send.isPending} onClick={() => send.mutate({ decision: 'approved' })}>{t.approve}</Button>
          <Button disabled={send.isPending} onClick={() => setRejecting(true)}>{t.reject}</Button>
        </div>
      ) : (
        <p className="text-sm font-semibold">{t.identityStatus[review.status as 'approved' | 'rejected']}{review.reason && <>: <bdi>{review.reason}</bdi></>}</p>
      )}
      {rejecting && (
        <Dialog title={t.reject} onClose={() => setRejecting(false)}>
          <form onSubmit={reject} className="space-y-4">
            <Field label={t.rejectReason} name="reason" required maxLength={200} dir="auto" autoFocus />
            <Button type="submit" look="primary" disabled={send.isPending}>{t.reject}</Button>
          </form>
        </Dialog>
      )}
    </li>
  )
}

export function Verifications() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? 'pending'
  const reviews = useVerifications(`?${new URLSearchParams({ status, page: params.get('page') ?? '1' })}`)
  return (
    <>
      <Title>{t.nav.verifications}</Title>
      <div className="mb-5 flex gap-2 overflow-x-auto">
        {(['pending', 'approved', 'rejected'] as const).map((value) => (
          <Button key={value} look={value === status ? 'primary' : 'plain'} aria-pressed={value === status} onClick={() => setParams({ status: value })}>{t.identityStatus[value]}</Button>
        ))}
      </div>
      <Loaded query={reviews}>
        {(page) =>
          page.count ? (
            <>
              <ul className="grid grid-cols-1 gap-4 md:grid-cols-2">{page.results.map((review) => <Card key={review.id} review={review} />)}</ul>
              <Pager count={page.count} />
            </>
          ) : (
            <Empty>{t.noReviews}</Empty>
          )
        }
      </Loaded>
    </>
  )
}
