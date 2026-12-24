/**
 * One key per money action, kept in sessionStorage under the method, path and body, so that a double
 * click, a reload or a lost answer repeats the same request and the server applies it once.
 */
import { api, ApiError } from './api/client'

// randomUUID is missing on plain-http LAN addresses.
const newKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, '0')).join('')

/**
 * True when the server answered the request itself. 401, 403 and 429 come before the key is looked up,
 * so an earlier try whose answer was lost may still have succeeded; so may one that ended in a 5xx.
 */
const answered = (error: unknown) =>
  error instanceof ApiError && error.status >= 400 && error.status < 500 && ![401, 403, 429].includes(error.status)

export async function once<T>(path: string, body: unknown): Promise<T> {
  const name = `idempotency:POST ${path} ${JSON.stringify(body)}`
  const key = sessionStorage.getItem(name) ?? newKey()
  sessionStorage.setItem(name, key)
  try {
    const answer = await api<T>(path, { method: 'POST', body, headers: { 'Idempotency-Key': key } })
    sessionStorage.removeItem(name)
    return answer
  } catch (error) {
    if (answered(error)) sessionStorage.removeItem(name)
    throw error
  }
}
