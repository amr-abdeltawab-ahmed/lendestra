import { beforeEach, expect, it, vi } from 'vitest'
import { once } from './idempotency'

const sent: string[] = []
const answer = (status: number) =>
  vi.stubGlobal('fetch', async (_: string, init: RequestInit) => {
    sent.push((init.headers as Record<string, string>)['Idempotency-Key'])
    if (!status) throw new TypeError('network')
    return new Response('{}', { status })
  })
const tryWith = async (status: number) => {
  answer(status)
  await once('/wallet/deposits', { amount: '5' }).catch(() => undefined)
  return sent.at(-1)!
}

beforeEach(() => {
  sessionStorage.clear()
  sent.length = 0
})

it('keeps the key while the outcome is unknown and drops it after an answer', async () => {
  const first = await tryWith(0)
  expect(first).toMatch(/^[0-9a-f]{32}$/)
  for (const status of [401, 403, 429, 500, 502]) expect(await tryWith(status)).toBe(first)
  expect(await tryWith(201)).toBe(first)
  const second = await tryWith(409)
  expect(second).not.toBe(first)
  expect(await tryWith(201)).not.toBe(second)
})
