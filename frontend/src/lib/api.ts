import axios from 'axios'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
})

apiClient.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('access_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401) {
      const refreshToken = localStorage.getItem('refresh_token')
      if (refreshToken) {
        try {
          const resp = await axios.post(`${API_URL}/api/v1/auth/refresh`, {
            refresh_token: refreshToken,
          })
          localStorage.setItem('access_token', resp.data.access_token)
          localStorage.setItem('refresh_token', resp.data.refresh_token)
          error.config.headers.Authorization = `Bearer ${resp.data.access_token}`
          return apiClient.request(error.config)
        } catch {
          localStorage.removeItem('access_token')
          localStorage.removeItem('refresh_token')
          window.location.href = '/login'
        }
      }
    }
    return Promise.reject(error)
  }
)

// Auth
export const authApi = {
  login: (username: string, password: string) =>
    apiClient.post('/auth/login', { username, password }),
  me: () => apiClient.get('/auth/me'),
  changePassword: (current_password: string, new_password: string) =>
    apiClient.post('/auth/change-password', { current_password, new_password }),
}

// Servers
export const serversApi = {
  list: (params?: Record<string, unknown>) => apiClient.get('/servers', { params }),
  get: (id: string) => apiClient.get(`/servers/${id}`),
  update: (id: string, data: Record<string, unknown>) => apiClient.patch(`/servers/${id}`, data),
  action: (id: string, action: string, reason?: string) =>
    apiClient.post(`/servers/${id}/action`, { action, reason }),
  bulkAction: (server_ids: string[], action: string, reason?: string) =>
    apiClient.post('/servers/bulk-action', { server_ids, action, reason }),
  metrics: (id: string) => apiClient.get(`/servers/${id}/metrics`),
}

// Schedules
export const schedulesApi = {
  list: (params?: Record<string, unknown>) => apiClient.get('/schedules', { params }),
  get: (id: string) => apiClient.get(`/schedules/${id}`),
  create: (data: Record<string, unknown>) => apiClient.post('/schedules', data),
  update: (id: string, data: Record<string, unknown>) => apiClient.patch(`/schedules/${id}`, data),
  delete: (id: string) => apiClient.delete(`/schedules/${id}`),
  createOverride: (id: string, data: Record<string, unknown>) =>
    apiClient.post(`/schedules/${id}/overrides`, data),
}

// Costs
export const costsApi = {
  summary: () => apiClient.get('/costs/summary'),
  trends: (days?: number, provider?: string) =>
    apiClient.get('/costs/trends', { params: { days, provider } }),
  budgetAlerts: () => apiClient.get('/costs/budget-alerts'),
  createBudgetAlert: (data: Record<string, unknown>) => apiClient.post('/costs/budget-alerts', data),
  rightsizing: () => apiClient.get('/costs/rightsizing'),
  anomalies: () => apiClient.get('/costs/anomalies'),
}

// Credentials
export const credentialsApi = {
  list: () => apiClient.get('/credentials'),
  create: (data: Record<string, unknown>) => apiClient.post('/credentials', data),
  validate: (id: string) => apiClient.post(`/credentials/${id}/validate`),
  delete: (id: string) => apiClient.delete(`/credentials/${id}`),
}

// Audit
export const auditApi = {
  list: (params?: Record<string, unknown>) => apiClient.get('/audit', { params }),
}
