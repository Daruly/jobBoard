import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import Link from 'next/link'
import { adminListJobs, adminUpdateJob, type Job } from '@/lib/api'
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
  let error: string | null = null
  try {
    jobs = await adminListJobs(token)
  } catch {
    error = 'Failed to load jobs. Check your token.'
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
