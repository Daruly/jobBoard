import Link from 'next/link'
import { getJobs, type Job } from '@/lib/api'

function JobCard({ job }: { job: Job }) {
  return (
    <Link href={`/jobs/${job.id}`} className="block group">
      <div className="bg-white rounded-xl border border-gray-200 p-6 hover:border-blue-400 hover:shadow-md transition-all duration-200">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-gray-900 group-hover:text-blue-600 transition-colors">
              {job.title}
            </h2>
            {job.location && (
              <p className="mt-1 text-sm text-gray-500">{job.location}</p>
            )}
            <p className="mt-2 text-sm text-gray-600 line-clamp-2">{job.description}</p>
          </div>
          <span className="shrink-0 inline-flex items-center rounded-full bg-green-50 px-2.5 py-0.5 text-xs font-medium text-green-700 border border-green-200">
            Open
          </span>
        </div>
        <div className="mt-4 flex items-center justify-between">
          <div className="flex items-center gap-3 text-xs text-gray-400">
            <span>
              {new Date(job.created_at).toLocaleDateString('en-US', {
                month: 'short',
                day: 'numeric',
                year: 'numeric',
              })}
            </span>
            <span aria-hidden>·</span>
            <span title="Views tracked in Redis">👁 {job.views ?? 0}</span>
          </div>
          <span className="text-sm font-medium text-blue-600 group-hover:underline">
            View &amp; Apply →
          </span>
        </div>
      </div>
    </Link>
  )
}

export default async function HomePage() {
  let jobs: Job[] = []
  let error: string | null = null

  try {
    jobs = await getJobs()
  } catch (e) {
    error = 'Could not load jobs. Please try again later.'
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Open Positions</h1>
        <p className="mt-2 text-gray-500">Find your next opportunity and apply today.</p>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-4 text-red-700">{error}</div>
      )}

      {!error && jobs.length === 0 && (
        <div className="rounded-lg bg-white border border-gray-200 p-12 text-center">
          <p className="text-gray-500">No open positions right now. Check back soon!</p>
        </div>
      )}

      <div className="flex flex-col gap-4">
        {jobs.map((job) => (
          <JobCard key={job.id} job={job} />
        ))}
      </div>
    </div>
  )
}
