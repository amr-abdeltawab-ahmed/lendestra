import { locale } from '../i18n'

/** An answer that is not a success. Status 0: no answer that can be read, so the outcome is unknown. */
export class ApiError extends Error {
  status: number
  code: string
  fields: Record<string, string[]>

  constructor(status: number, body: { code?: string; message?: string; fields?: Record<string, string[]> } = {}) {
    super(body.message ?? '')
    this.status = status
    this.code = body.code ?? ''
    this.fields = body.fields ?? {}
  }
}

// Read at each request: signing in replaces the token.
const csrfToken = () => /(?:^|; )lendestra_csrf=([^;]*)/.exec(document.cookie)?.[1] ?? ''

export async function api<T>(path: string, { method = 'GET', body, headers }: { method?: string; body?: unknown; headers?: Record<string, string> } = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: {
        'Accept-Language': locale(),
        ...(method !== 'GET' && { 'X-CSRFToken': csrfToken() }),
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
        ...headers,
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0)
  }
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => undefined)
  if (!response.ok) throw new ApiError(response.status, data)
  if (data === undefined) throw new ApiError(0)
  return data as T
}
