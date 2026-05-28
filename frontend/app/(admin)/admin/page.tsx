import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import Link from 'next/link'
import { adminGetStats, adminListJobs, adminUpdateJob, type Job, type Stats } from '@/lib/api'
import { logoutAction } from './login/actions'
import { revalidatePath } from 'next/cache'

async function toggleJobAction(formData: FormData) {
  'use server'
  const cookieStore = await cookies()
  const token = cookieStore.get('admin_token')?.value ?? ''
  const id = Number(formData.get('id'))
  const isOpen = formData.get('is_open') === 'true'
  await adminUpdateJob(token, id, { is_open: !isOpen })
  revalidatePath('/admin')
}

export default async function AdminDashboard() {
  const cookieStore = await cookies()
  const token = cookieStore.get('admin_token')?.value
  if (!token) redirect('/admin/login')

  let jobs: Job[] = []
  let stats: Stats | null = null
  let error: string | null = null
  try {
    ;[jobs, stats] = await Promise.all([adminListJobs(token), adminGetStats(token)])
  } catch {
    error = 'Session expired or backend unreachable. Sign in again.'
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
          <h1 className="text-xl font-bold text-gray-900">Admin Dashboard</h1>
          <div className="flex items-center gap-4">
            <Link href="/admin/applications" className="text-sm text-blue-600 hover:underline">
              Applications
            </Link>
            <form action={logoutAction}>
              <button type="submit" className="text-sm text-gray-500 hover:text-red-600">
                Sign Out
              </button>
            </form>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8">
        {stats && (
          <section aria-label="Application statistics" className="mb-8">
            <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">
              Applications (Redis-backed live counters)
            </h2>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="bg-white rounded-xl border border-gray-200 p-4">
                <div className="text-xs text-gray-500">Today</div>
                <div className="mt-1 text-2xl font-bold text-gray-900">{stats.today}</div>
              </div>
              <div className="bg-white rounded-xl border border-gray-200 p-4">
                <div className="text-xs text-gray-500">Last 7 days</div>
                <div className="mt-1 text-2xl font-bold text-gray-900">{stats.week}</div>
              </div>
              <div className="bg-white rounded-xl border border-gray-200 p-4 col-span-2 flex items-end gap-1 h-20">
                {stats.last_7_days.map((d) => {
                  const max = Math.max(1, ...stats!.last_7_days.map((x) => x.count))
                  const h = Math.max(4, Math.round((d.count / max) * 56))
                  return (
                    <div
                      key={d.date}
                      title={`${d.date}: ${d.count}`}
                      className="flex-1 bg-blue-500 rounded-t opacity-80 hover:opacity-100 transition-opacity"
                      style={{ height: `${h}px` }}
                    />
                  )
                })}
              </div>
            </div>
          </section>
        )}

        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold text-gray-900">Job Listings</h2>
          <Link
            href="/admin/new"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 transition-colors"
          >
            + New Job
          </Link>
        </div>

        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 p-4 text-red-700 mb-4">{error}</div>
        )}

        <div className="flex flex-col gap-3">
          {jobs.map((job) => (
            <div key={job.id} className="bg-white rounded-xl border border-gray-200 p-5 flex items-center justify-between gap-4">
              <div>
                <span className="font-medium text-gray-900">{job.title}</span>
                {job.location && <span className="ml-2 text-sm text-gray-500">{job.location}</span>}
                <span className={`ml-3 inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${job.is_open ? 'bg-green-50 text-green-700 border border-green-200' : 'bg-gray-100 text-gray-500 border border-gray-200'}`}>
                  {job.is_open ? 'Open' : 'Closed'}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <Link
                  href={`/admin/applications?job_id=${job.id}`}
                  className="text-sm text-blue-600 hover:underline"
                >
                  Applications
                </Link>
                <form action={toggleJobAction}>
                  <input type="hidden" name="id" value={job.id} />
                  <input type="hidden" name="is_open" value={String(job.is_open)} />
                  <button
                    type="submit"
                    className="text-sm text-gray-500 hover:text-gray-800 underline"
                  >
                    {job.is_open ? 'Close' : 'Reopen'}
                  </button>
                </form>
              </div>
            </div>
          ))}
          {jobs.length === 0 && !error && (
            <p className="text-gray-500 text-center py-8">No jobs yet. Create one!</p>
          )}
        </div>
      </main>
    </div>
  )
}
