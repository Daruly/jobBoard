import { NextRequest, NextResponse } from 'next/server'
import { cookies } from 'next/headers'
import { verifyMagicLink } from '@/lib/api'

export async function GET(req: NextRequest) {
  const token = req.nextUrl.searchParams.get('token')
  if (!token) {
    return NextResponse.redirect(new URL('/admin/login?error=missing_token', req.url))
  }
  try {
    const session = await verifyMagicLink(token)
    const store = await cookies()
    store.set({
      name: 'admin_token',
      value: session.session_token,
      httpOnly: true,
      path: '/',
      sameSite: 'lax',
      secure: process.env.NODE_ENV === 'production',
      maxAge: 60 * 60 * 24,
    })
    return NextResponse.redirect(new URL('/admin', req.url))
  } catch (error) {
    console.error('[admin/auth/callback] verifyMagicLink failed', { error })
    return NextResponse.redirect(new URL('/admin/login?error=invalid_link', req.url))
  }
}
