const BASE = "/api"

interface AnalyzeRequest {
  text: string
  source?: string
}

interface AnalyzeResponse {
  status: string
  id: string
  resumen: Record<string, unknown>
}

interface HistoryItem {
  timestamp: string
  ataque_detectado: boolean
  nivel_sofisticacion: string
  actor_sospechoso: string
  nivel_urgencia: string
  target_demografico: string
}

let authToken: string | null = localStorage.getItem("auth_token")
let refreshToken: string | null = localStorage.getItem("refresh_token")

export function setTokens(access: string, refresh: string) {
  authToken = access
  refreshToken = refresh
  localStorage.setItem("auth_token", access)
  localStorage.setItem("refresh_token", refresh)
}

export function clearTokens() {
  authToken = null
  refreshToken = null
  localStorage.removeItem("auth_token")
  localStorage.removeItem("refresh_token")
}

export function getAuthToken(): string | null {
  return authToken
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> || {}),
  }
  if (authToken) {
    headers["Authorization"] = `Bearer ${authToken}`
  }
  if (!headers["Content-Type"] && options.body) {
    headers["Content-Type"] = "application/json"
  }
  const res = await fetch(`${BASE}${path}`, { ...options, headers })
  if (res.status === 401 && refreshToken) {
    try {
      const refreshRes = await fetch(`${BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })
      if (refreshRes.ok) {
        const data = await refreshRes.json()
        setTokens(data.access_token, data.refresh_token)
        headers["Authorization"] = `Bearer ${authToken}`
        const retryRes = await fetch(`${BASE}${path}`, { ...options, headers })
        if (!retryRes.ok) throw new Error(`Error ${retryRes.status}`)
        return retryRes.json()
      }
    } catch { /* fall through */ }
    clearTokens()
    window.location.href = "/login"
    throw new Error("Sesión expirada")
  }
  if (!res.ok) throw new Error(`Error ${res.status}: ${await res.text()}`)
  return res.json()
}

export async function login(username: string, password: string): Promise<void> {
  const res = await fetch(`${BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  })
  if (!res.ok) throw new Error("Credenciales inválidas")
  const data = await res.json()
  setTokens(data.access_token, data.refresh_token)
}

export async function analyzeText(text: string, source = "api"): Promise<AnalyzeResponse> {
  return request<AnalyzeResponse>("/analyze", {
    method: "POST",
    body: JSON.stringify({ text, source } as AnalyzeRequest),
  })
}

export async function getHistory(limit = 10): Promise<HistoryItem[]> {
  return request<HistoryItem[]>(`/history?limit=${limit}`)
}

export async function getHealth(): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>("/health")
}

export async function getStats(): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>("/stats")
}

export async function getReport(id: string): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>(`/report/${id}`)
}
