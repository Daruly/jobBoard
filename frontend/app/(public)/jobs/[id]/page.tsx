'use client'

import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { getJob, applyToJob, type ApiError, type Job } from '@/lib/api'

function formatRemaining(seconds: number): string {
  if (seconds <= 0) return 'now'
  const mins = Math.ceil(seconds / 60)
  if (mins < 60) return `${mins} min`
  const hrs = Math.floor(mins / 60)
  const rem = mins % 60
  return rem === 0 ? `${hrs}h` : `${hrs}h ${rem}m`
}

export default function JobDetailPage() {
  const { id } = useParams<{ id: string }>()
  const router = useRouter()

  const [job, setJob] = useState<Job | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [cooldownUntil, setCooldownUntil] = useState<number | null>(null)
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    getJob(Number(id))
      .then(setJob)
      .catch(() => setError('Job not found.'))
      .finally(() => setLoading(false))
  }, [id])

  useEffect(() => {
    if (cooldownUntil === null) return
    const t = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(t)
  }, [cooldownUntil])

  const cooldownRemaining =
    cooldownUntil !== null ? Math.max(0, Math.round((cooldownUntil - now) / 1000)) : 0
  const cooldownActive = cooldownRemaining > 0

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setSubmitting(true)
    setSubmitError(null)
    try {
      await applyToJob(Number(id), { name, email, message })
      setSubmitted(true)
    } catch (err: unknown) {
      const apiErr = err as ApiError
      if (apiErr?.status === 429) {
        const payload = apiErr.payload as { retry_after_seconds?: number; message?: string } | undefined
        const retry = payload?.retry_after_seconds ?? 3600
        setCooldownUntil(Date.now() + retry * 1000)
        setSubmitError(
          payload?.message ?? 'You may only submit one application per hour for this email.',
        )
      } else {
        const msg = err instanceof Error ? err.message : 'Failed to submit application'
        setSubmitError(msg)
      }
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <div className="py-12 text-center text-gray-400">Loading…</div>
  if (error || !job)
    return (
      <div className="rounded-lg bg-red-50 border border-red-200 p-4 text-red-700">
        {error ?? 'Job not found.'}
      </div>
    )

  return (
    <div className="max-w-2xl mx-auto">
      <button
        onClick={() => router.back()}
        className="mb-6 text-sm text-blue-600 hover:underline"
      >
        ← Back to all jobs
      </button>

      <div className="bg-white rounded-xl border border-gray-200 p-8 mb-8">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{job.title}</h1>
            {job.location && <p className="mt-1 text-gray-500">{job.location}</p>}
            <p className="mt-2 text-xs text-gray-400" title="Views counted in Redis">
              👁 {job.views ?? 0} views
            </p>
          </div>
          <span className="shrink-0 inline-flex items-center rounded-full bg-green-50 px-3 py-1 text-sm font-medium text-green-700 border border-green-200">
            Open
          </span>
        </div>
        <p className="mt-6 text-gray-700 whitespace-pre-wrap">{job.description}</p>
      </div>

      {submitted ? (
        <div className="rounded-xl bg-green-50 border border-green-200 p-8 text-center">
          <h2 className="text-xl font-semibold text-green-800">Application submitted!</h2>
          <p className="mt-2 text-green-700">Check your email for a confirmation message.</p>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 p-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-6">Apply for this position</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Full Name</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="Jane Smith"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
              <input
                required
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="jane@example.com"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Cover Message</label>
              <textarea
                required
                rows={5}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="Tell us about yourself and why you're a great fit…"
              />
            </div>
            {submitError && (
              <p className="text-sm text-red-600">{submitError}</p>
            )}
            {cooldownActive && (
              <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 text-sm text-amber-800">
                You can apply again in <strong>{formatRemaining(cooldownRemaining)}</strong>.
                <span className="block text-xs text-amber-700 mt-1">
                  (cooldown TTL read from Redis)
                </span>
              </div>
            )}
            <button
              type="submit"
              disabled={submitting || cooldownActive}
              className="rounded-lg bg-blue-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {submitting ? 'Submitting…' : 'Submit Application'}
            </button>
          </form>
        </div>
      )}
    </div>
  )
}
