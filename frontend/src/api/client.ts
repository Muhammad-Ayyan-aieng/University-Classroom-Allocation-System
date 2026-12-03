const TOKEN_KEY = 'ucas_token'

export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (t: string) => sessionStorage.setItem(TOKEN_KEY, t),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
}

/** Error from the API. `detail` holds the backend's {code, message, ...} object when present. */
export class ApiError extends Error {
  status: number
  code: string | undefined
  detail: Record<string, unknown> | undefined

  constructor(status: number, body: unknown) {
    const detail = (body as { detail?: unknown })?.detail
    let message = `Request failed (${status})`
    let code: string | undefined
    let obj: Record<string, unknown> | undefined
    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail)) {
      // FastAPI validation errors
      message = detail
        .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`)
        .join('; ')
      code = 'validation_error'
    } else if (detail && typeof detail === 'object') {
      obj = detail as Record<string, unknown>
      message = String(obj.message ?? message)
      code = obj.code as string | undefined
    }
    super(message)
    this.status = status
    this.code = code
    this.detail = obj
  }
}

export const UNAUTHORIZED_EVENT = 'ucas:unauthorized'

type Query = Record<string, string | number | boolean | null | undefined>

function withQuery(path: string, query?: Query): string {
  if (!query) return path
  const params = new URLSearchParams()
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== null && v !== '') params.set(k, String(v))
  }
  const qs = params.toString()
  return qs ? `${path}?${qs}` : path
}

async function request<T>(method: string, path: string, body?: unknown, query?: Query): Promise<T> {
  const headers: Record<string, string> = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload: BodyInit | undefined
  if (body instanceof URLSearchParams) {
    payload = body
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  const res = await fetch(withQuery(path, query), { method, headers, body: payload })
  if (res.status === 401 && token) {
    tokenStore.clear()
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
  }
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data)
  return data as T
}

export const api = {
  get: <T>(path: string, query?: Query) => request<T>('GET', path, undefined, query),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body),
  patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, body),
  del: <T = void>(path: string) => request<T>('DELETE', path),
  login: (username: string, password: string) =>
    request<{ access_token: string }>('POST', '/api/auth/login', new URLSearchParams({ username, password })),
}
