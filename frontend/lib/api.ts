const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

export interface Job {
  id: number
  title: string
  description: string
  location: string | null
  is_open: boolean
  created_at: string
}

export interface Application {
  id: number
  job_id: number
  name: string
  email: string
  message: string
  created_at: string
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
    let detail = res.statusText
    try {
      const body = await res.json()
      if (typeof body?.detail === 'string') detail = body.detail
    } catch {
      // non-JSON error body; keep statusText
    }
    throw new Error(detail)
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
