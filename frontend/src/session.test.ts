import { expect, it, vi } from 'vitest'

const user = { id: 1, email: 'omar@example.com', name: 'Omar', role: 'borrower', identity_status: 'approved' }
const answer = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

it('goes to sign in, not blank, when the session has ended at a password change', async () => {
  let ended = false
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (!url.endsWith('/auth/password')) return answer({ user: ended ? null : user })
    ended = true
    return answer({ code: 'not_authenticated' }, 401)
  }))
  const errors = vi.spyOn(console, 'error')
  history.pushState(null, '', '/account')
  document.body.innerHTML = '<div id="root"></div>'
  await import('./main') // the real app
  const form = await vi.waitFor(() => document.querySelector<HTMLInputElement>('input[name=old]')!.form!)
  for (const input of form.querySelectorAll('input')) input.value = 'a-password-of-some-length'
  form.requestSubmit()
  await vi.waitFor(() => expect(document.querySelector('input[type=email]')).not.toBeNull())
  expect(location.pathname).toBe('/signin')
  expect(errors).not.toHaveBeenCalled()
})
