const ORG_KEY = 'novu.activeOrg'

export function getActiveOrg() {
  try { return localStorage.getItem(ORG_KEY) } catch { return null }
}

export function setActiveOrg(id) {
  try { if (id) localStorage.setItem(ORG_KEY, id); else localStorage.removeItem(ORG_KEY) } catch { /* storage unavailable */ }
}

export class ApiError extends Error {
  constructor(status, message, fields) {
    super(message)
    this.status = status
    this.fields = fields || {}
  }
}

const readCsrf = () => document.cookie.split('; ').find(c => c.startsWith('csrftoken='))?.slice(10)

// Django's CSRF protection: unsafe requests echo the csrftoken cookie back in X-CSRFToken.
async function csrfToken() {
  if (!readCsrf()) await fetch('/api/auth/csrf', { credentials: 'same-origin' })
  return readCsrf()
}

export async function api(method, url, body) {
  const org = getActiveOrg()
  const csrf = method === 'GET' ? null : await csrfToken()
  const res = await fetch(url, {
    method,
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(org && { 'X-Org-Id': org }), ...(csrf && { 'X-CSRFToken': csrf }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = res.headers.get('content-type')?.includes('application/json') ? await res.json() : null
  if (!res.ok) throw new ApiError(res.status, data?.error || 'Something went wrong. Please try again.', data?.fields)
  return data
}

export const get = url => api('GET', url)
export const post = (url, body = {}) => api('POST', url, body)
export const patch = (url, body) => api('PATCH', url, body)
export const put = (url, body) => api('PUT', url, body)
export const del = url => api('DELETE', url)

export async function download(url) {
  const org = getActiveOrg()
  const res = await fetch(url, { headers: org ? { 'X-Org-Id': org } : {} })
  if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => null))?.error || 'Download failed.')
  const name = decodeURIComponent(res.headers.get('content-disposition')?.match(/filename="(.+)"/)?.[1] || 'download')
  const href = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href, download: name })
  a.click()
  URL.revokeObjectURL(href)
}
