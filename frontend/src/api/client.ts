import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  withCredentials: true,
})

// Parallel 401 request larning hammasi refresh trigger qilmasligi uchun singleton
let _refreshPromise: Promise<{ role?: string; username?: string }> | null = null

function redirectToLogin() {
  localStorage.removeItem('role')
  localStorage.removeItem('username')
  if (!window.location.pathname.startsWith('/login')) {
    window.location.href = '/login'
  }
}

// 401 → /auth/refresh → qayta urinib ko'rish. Token tugaganda sessiya davom etadi.
async function handle401(err: any, instance: ReturnType<typeof axios.create>) {
  if (err.response?.status !== 401) return Promise.reject(err)

  const originalRequest = err.config
  if (originalRequest._retry || originalRequest.url?.includes('/auth/')) {
    redirectToLogin()
    return Promise.reject(err)
  }

  originalRequest._retry = true

  // Agar boshqa so'rov allaqachon refresh qilayotgan bo'lsa — uning natijasini kutamiz
  if (!_refreshPromise) {
    _refreshPromise = api.post<{ role?: string; username?: string }>('/auth/refresh')
      .then(r => r.data)
      .finally(() => { _refreshPromise = null })
  }

  try {
    const data = await _refreshPromise
    if (data?.role) localStorage.setItem('role', data.role)
    if (data?.username) localStorage.setItem('username', data.username)
    return instance(originalRequest)
  } catch {
    redirectToLogin()
    return Promise.reject(err)
  }
}

api.interceptors.response.use(
  (res: any) => res,
  (err: any) => handle401(err, api)
)

// Global axios instance uchun ham xuddi shu interceptor — raw axios ishlatilgan
// sahifalar (Logs, Dashboard, va b.) 401 bo'lganda avtomatik refresh bo'ladi.
axios.defaults.withCredentials = true
axios.interceptors.response.use(
  (res: any) => res,
  (err: any) => handle401(err, axios as any)
)

export default api
