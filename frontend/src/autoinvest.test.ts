import { expect, it, vi } from 'vitest'

const user = { id: 2, email: 'huda@example.com', name: 'Huda', role: 'lender', identity_status: 'approved' }
const answer = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

it('saves a rule typed with Arabic digits and shows an error on a grade without breaking', async () => {
  let sent: unknown
  vi.stubGlobal('fetch', vi.fn(async (url: string, options: RequestInit) => {
    if (url.endsWith('/auth/session')) return answer({ user })
    if (options.method !== 'POST') return answer({ count: 0, results: [] })
    sent = JSON.parse(String(options.body))
    return answer({ code: 'validation_error', message: 'Check the fields.', fields: { grades: { 0: ['Not a grade.'] } } }, 400)
  }))
  history.pushState(null, '', '/auto-invest')
  document.body.innerHTML = '<div id="root"></div>'
  await import('./main') // the real app
  await vi.waitFor(() => [...document.querySelectorAll('button')].find((b) => b.textContent === 'New rule')!.click())
  const form = await vi.waitFor(() => document.querySelector('form')!)
  const type = (name: string, value: string) => (form.querySelector<HTMLInputElement>(`input[name=${name}]`)!.value = value)
  form.querySelector<HTMLInputElement>('input[value=B]')!.checked = true
  type('max_term', '١٢')
  type('amount_per_loan', '٥٠٫٥')
  type('max_exposure', '500')
  type('cash_reserve', '٠')
  form.requestSubmit()
  await vi.waitFor(() => expect(document.body.textContent).toContain('Not a grade.'))
  expect(sent).toEqual({ grades: ['B'], max_term: '12', amount_per_loan: '50.5', max_exposure: '500', cash_reserve: '0', active: true })
})
