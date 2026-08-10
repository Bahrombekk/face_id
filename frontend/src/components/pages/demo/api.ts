// ── API helpers ────────────────────────────────────────────────────
// apiKey berilsa — x-api-key bilan (loyiha konteksti). Berilmasa — JWT
// cookie (admin). Ilgari apiKey e'tiborsiz qolib, loyiha demo'si admin/org
// kontekstida ishlab, noto'g'ri tenantga yozardi.
export function makeApi(apiKey?: string) {
  const apiFetch = (path: string, opts?: RequestInit) =>
    fetch(`/api/${path}`, {
      ...opts,
      credentials: 'include',
      headers: {
        ...(apiKey ? { 'x-api-key': apiKey } : {}),
        ...(opts?.headers ?? {}),
      },
    })
  const apiPost = (path: string, body: object) =>
    apiFetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }).then(async r => {
      const data = await r.json().catch(() => ({}))
      if (!r.ok) return Promise.reject({ status: r.status, detail: data.detail || data.message || 'Xato yuz berdi' })
      return data
    })
  return { apiFetch, apiPost }
}
