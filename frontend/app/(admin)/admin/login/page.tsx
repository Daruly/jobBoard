import { requestMagicLinkAction } from './actions'

interface LoginPageProps {
  searchParams: Promise<{ sent?: string; error?: string }>
}

export default async function LoginPage({ searchParams }: LoginPageProps) {
  const params = await searchParams
  const sent = params.sent === '1'
  const errorMsg =
    params.error === 'missing_token'
      ? 'Sign-in link is missing a token. Please request a new one.'
      : params.error === 'invalid_link'
        ? 'That sign-in link is invalid or expired. Please request a new one.'
        : null

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
      <div className="w-full max-w-sm bg-white rounded-xl border border-gray-200 p-8 shadow-sm">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">Admin sign-in</h1>
        <p className="text-sm text-gray-500 mb-6">
          Enter your admin email. We&apos;ll send a one-time sign-in link.
        </p>

        {errorMsg && (
          <div className="mb-4 rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">
            {errorMsg}
          </div>
        )}

        {sent ? (
          <div className="rounded-lg bg-green-50 border border-green-200 p-4 text-sm text-green-800">
            <p className="font-medium">Check your email.</p>
            <p className="mt-1">
              If the address is on the admin whitelist, a sign-in link is on its way. The link expires in 10 minutes.
            </p>
          </div>
        ) : (
          <form action={requestMagicLinkAction} className="flex flex-col gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
              <input
                name="email"
                type="email"
                required
                autoComplete="email"
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="you@example.com"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 transition-colors"
            >
              Send sign-in link
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
