import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import Link from 'next/link'
import { adminListApplications, type Application } from '@/lib/api'

interface Props {
  searchParams: Promise<{ job_id?: string }>
}

export default async function ApplicationsPage({ searchParams }: Props) {
  const cookieStore = await cookies()
  const token = cookieStore.get('admin_token')?.value
  if (!token) redirect('/admin/login')

  const { job_id } = await searchParams
  const jobId = job_id ? Number(job_id) : undefined

  let applications: Application[] = []
  let error: string | null = null
  try {
    applications = await adminListApplications(token, jobId)
  } catch {
    error = 'Failed to load applications.'
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center gap-4">
          <Link href="/admin" className="text-sm text-blue-600 hover:underline">← Dashboard</Link>
          <h1 className="text-xl font-bold text-gray-900">
            Applications {jobId ? `(Job #${jobId})` : '(All)'}
          </h1>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8">
        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 p-4 text-red-700 mb-4">{error}</div>
        )}

        {applications.length === 0 && !error && (
          <p className="text-gray-500 text-center py-12">No applications yet.</p>
        )}

        <div className="flex flex-col gap-4">
          {applications.map((app) => (
            <div key={app.id} className="bg-white rounded-xl border border-gray-200 p-6">
              <div className="flex items-start justify-between gap-4 mb-3">
                <div>
                  <span className="font-semibold text-gray-900">{app.name}</span>
                  <span className="ml-2 text-sm text-gray-500">{app.email}</span>
                </div>
                <div className="text-right shrink-0">
                  <span className="text-xs text-gray-400">Job #{app.job_id}</span>
                  <p className="text-xs text-gray-400">
                    {new Date(app.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
                  </p>
                </div>
              </div>
              <p className="text-sm text-gray-700 whitespace-pre-wrap">{app.message}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  )
}
