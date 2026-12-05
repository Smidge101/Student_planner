import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../api'
import { useRequestPasswordReset } from '../auth'
import AuthCard from '../components/AuthCard'

export default function ForgotPassword() {
  const request = useRequestPasswordReset()
  const [email, setEmail] = useState('')
  const error = request.error instanceof ApiError ? request.error : null

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    request.mutate({ email })
  }

  if (request.isSuccess) {
    return (
      <AuthCard title="Check your email" subtitle={request.data.detail}>
        <p className="form-note">The link works for 1 hour. Didn't get it? Check spam, or try again in a minute.</p>
        <p className="auth-switch"><Link to="/login">Back to log in</Link></p>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Forgot your password?" subtitle="Enter your account's email and we'll send you a reset link.">
      <form onSubmit={onSubmit} className="form" noValidate>
        {error?.detail && <p className="form-error" role="alert">{error.detail}</p>}
        <label className="field">
          <span>Email</span>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required autoFocus />
          {error?.field('email') && <small className="field-error">{error.field('email')}</small>}
        </label>
        <button className="btn btn-primary btn-block" disabled={request.isPending || !email.includes('@')}>
          {request.isPending ? 'Sending…' : 'Send reset link'}
        </button>
      </form>
      <p className="auth-switch">Remembered it? <Link to="/login">Log in</Link></p>
    </AuthCard>
  )
}
