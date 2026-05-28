const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

export interface Job {
  id: number
  title: string
  description: string
  location: string | null
  is_open: boolean
  created_at: string
  views?: number
}

export interface Application {
  id: number
  job_id: number
  name: string
  email: string
  message: string
  created_at: string
}

export interface StatsDay {
  date: string
  count: number
}

export interface Stats {
  today: number
  week: number
  last_7_days: StatsDay[]
}

export interface AuthSession {
  session_token: string
  email: string
}

export interface ApiError extends Error {
  status: number
  payload?: unknown
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers ?? {}) },
  })
  if (!res.ok) {
    let detail: unknown = res.statusText
    try {
      const body = await res.json()
      detail = body?.detail ?? body
    } catch {
      // non-JSON error body; keep statusText
    }
    const message =
      typeof detail === 'string'
        ? detail
        : (detail as { message?: string })?.message ?? res.statusText
    const err = new Error(message) as ApiError
    err.status = res.status
    err.payload = detail
    throw err
  }
  return res.json() as Promise<T>
}

// ── Public ────────────────────────────────────────────────────────────────────

export function getJobs(): Promise<Job[]> {
  return request<Job[]>('/jobs', { cache: 'no-store' })
}

export function getJob(id: number): Promise<Job> {
  return request<Job>(`/jobs/${id}`, { cache: 'no-store' })
}

export function applyToJob(
  jobId: number,
  body: { name: string; email: string; message: string },
): Promise<Application> {
  return request<Application>(`/jobs/${jobId}/apply`, {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

// ── Auth ──────────────────────────────────────────────────────────────────────

export function requestMagicLink(email: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>('/admin/auth/request', {
    method: 'POST',
    body: JSON.stringify({ email }),
  })
}

export function verifyMagicLink(token: string): Promise<AuthSession> {
  return request<AuthSession>('/admin/auth/verify', {
    method: 'POST',
    body: JSON.stringify({ token }),
  })
}

export function logoutAdmin(token: string): Promise<void> {
  return fetch(`${API_URL}/admin/auth/logout`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  }).then(() => undefined)
}

// ── Admin ─────────────────────────────────────────────────────────────────────

export function adminListJobs(token: string): Promise<Job[]> {
  return request<Job[]>('/admin/jobs', {
    cache: 'no-store',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export function adminCreateJob(
  token: string,
  body: { title: string; description: string; location?: string; is_open?: boolean },
): Promise<Job> {
  return request<Job>('/admin/jobs', {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  })
}

export function adminUpdateJob(
  token: string,
  id: number,
  body: Partial<{ title: string; description: string; location: string; is_open: boolean }>,
): Promise<Job> {
  return request<Job>(`/admin/jobs/${id}`, {
    method: 'PATCH',
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  })
}

export function adminListApplications(
  token: string,
  jobId?: number,
): Promise<Application[]> {
  const qs = jobId != null ? `?job_id=${jobId}` : ''
  return request<Application[]>(`/admin/applications${qs}`, {
    cache: 'no-store',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export function adminGetStats(token: string): Promise<Stats> {
  return request<Stats>('/admin/stats', {
    cache: 'no-store',
    headers: { Authorization: `Bearer ${token}` },
  })
}
