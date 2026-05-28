import { completeSignInAction } from './actions'

interface CallbackPageProps {
  searchParams: Promise<{ token?: string }>
}

export default async function CallbackPage({ searchParams }: CallbackPageProps) {
  const { token } = await searchParams

  if (!token) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
        <div className="w-full max-w-sm bg-white rounded-xl border border-gray-200 p-8 shadow-sm text-center">
          <h1 className="text-xl font-semibold text-gray-900">Missing sign-in token</h1>
          <p className="mt-2 text-sm text-gray-500">
            This sign-in link is incomplete. Request a new one from the login page.
          </p>
          <a
            href="/admin/login"
            className="mt-6 inline-block rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Back to sign-in
          </a>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
      <div className="w-full max-w-sm bg-white rounded-xl border border-gray-200 p-8 shadow-sm text-center">
        <h1 className="text-xl font-semibold text-gray-900">Confirm sign-in</h1>
        <p className="mt-2 text-sm text-gray-500">
          Click the button below to complete your sign-in. The link is only valid for a single click.
        </p>
        <form action={completeSignInAction} className="mt-6">
          <input type="hidden" name="token" value={token} />
          <button
            type="submit"
            className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Sign in to Admin
          </button>
        </form>
      </div>
    </div>
  )
}
