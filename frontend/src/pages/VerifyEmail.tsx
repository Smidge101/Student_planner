import { useEffect, useRef } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { ApiError } from '../api'
import { useMe, useVerifyEmail } from '../auth'
import AuthCard from '../components/AuthCard'

/** Opened from the link in the confirmation email; works logged in or out. */
export default function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const { data: me } = useMe()
  const verify = useVerifyEmail()
  const sent = useRef(false)

  useEffect(() => {
    if (token && !sent.current) {
      sent.current = true // React's dev mode runs effects twice; only confirm once
      verify.mutate(token)
    }
  }, [token, verify])

  const next = me ? <Link to="/dashboard" className="btn btn-primary">Go to my dashboard</Link>
    : <Link to="/login" className="btn btn-primary">Log in</Link>

  if (!token) {
    return <AuthCard title="Link not complete" subtitle="Open the link from your email again.">{next}</AuthCard>
  }
  if (verify.isSuccess) {
    return (
      <AuthCard title="Email confirmed!" subtitle={`Reminders will go to ${verify.data.email}.`}>
        {next}
      </AuthCard>
    )
  }
  if (verify.isError) {
    const detail = verify.error instanceof ApiError ? verify.error.detail : ''
    return (
      <AuthCard title="That link didn't work" subtitle={detail || 'Please try again.'}>
        {me ? <Link to="/settings?tab=account" className="btn btn-primary">Send a new link</Link> : next}
      </AuthCard>
    )
  }
  return (
    <AuthCard title="Confirming your email…" subtitle="One moment.">
      <span className="spinner" role="status" aria-label="Confirming" />
    </AuthCard>
  )
}
