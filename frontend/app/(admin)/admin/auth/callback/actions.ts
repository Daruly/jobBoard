'use server'

import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { verifyMagicLink } from '@/lib/api'

export async function completeSignInAction(formData: FormData) {
  const token = formData.get('token')?.toString() ?? ''
  if (!token) {
    redirect('/admin/login?error=missing_token')
  }

  let sessionToken: string
  try {
    const session = await verifyMagicLink(token)
    sessionToken = session.session_token
  } catch (error) {
    console.error('[admin/auth/callback] verifyMagicLink failed', { error })
    redirect('/admin/login?error=invalid_link')
  }

  const store = await cookies()
  store.set({
    name: 'admin_token',
    value: sessionToken,
    httpOnly: true,
    path: '/',
    sameSite: 'lax',
    secure: process.env.NODE_ENV === 'production',
    maxAge: 60 * 60 * 24,
  })

  redirect('/admin')
}
