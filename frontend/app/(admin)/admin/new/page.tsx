import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { adminCreateJob } from '@/lib/api'
import { revalidatePath } from 'next/cache'

async function createJobAction(formData: FormData) {
  'use server'
  const cookieStore = await cookies()
  const token = cookieStore.get('admin_token')?.value ?? ''
  const title = formData.get('title')?.toString().trim() ?? ''
  const description = formData.get('description')?.toString().trim() ?? ''
  const location = formData.get('location')?.toString().trim() || undefined
  try {
    await adminCreateJob(token, { title, description, location, is_open: true })
  } catch (error) {
    console.error('[admin/new] createJobAction failed', {
      apiUrl: process.env.NEXT_PUBLIC_API_URL,
      tokenLen: token.length,
      error: error instanceof Error ? error.message : String(error),
    })
    throw error
  }
  revalidatePath('/admin')
  redirect('/admin')
}

export default function NewJobPage() {
  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
      <div className="w-full max-w-lg bg-white rounded-xl border border-gray-200 p-8 shadow-sm">
        <h1 className="text-2xl font-bold text-gray-900 mb-6">Create New Job</h1>
        <form action={createJobAction} className="flex flex-col gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Job Title *</label>
            <input
              name="title"
              required
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Senior Software Engineer"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Location</label>
            <input
              name="location"
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Remote / New York, NY"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Description *</label>
            <textarea
              name="description"
              required
              rows={6}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Describe the role, responsibilities, and requirements…"
            />
          </div>
          <div className="flex gap-3 pt-2">
            <button
              type="submit"
              className="flex-1 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 transition-colors"
            >
              Create Job
            </button>
            <a
              href="/admin"
              className="flex-1 rounded-lg border border-gray-300 px-4 py-2.5 text-sm font-semibold text-gray-700 hover:bg-gray-50 transition-colors text-center"
            >
              Cancel
            </a>
          </div>
        </form>
      </div>
    </div>
  )
}
