'use server'

import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { logoutAdmin, requestMagicLink } from '@/lib/api'

export async function requestMagicLinkAction(formData: FormData) {
  const email = formData.get('email')?.toString().trim() ?? ''
  if (!email) {
    redirect('/admin/login?error=missing_email')
  }
  try {
    await requestMagicLink(email)
  } catch (error) {
    console.error('[admin/login] requestMagicLink failed', { email, error })
  }
  // Always redirect to the same "check your email" state to avoid leaking
  // whether the email is whitelisted.
  redirect('/admin/login?sent=1')
}

export async function logoutAction() {
  const cookieStore = await cookies()
  const token = cookieStore.get('admin_token')?.value
  cookieStore.delete('admin_token')
  if (token) {
    try {
      await logoutAdmin(token)
    } catch (error) {
      console.error('[admin/login] logoutAdmin failed', { error })
    }
  }
  redirect('/admin/login')
}
