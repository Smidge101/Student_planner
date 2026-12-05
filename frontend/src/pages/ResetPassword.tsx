import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { ApiError } from '../api'
import { useConfirmPasswordReset } from '../auth'
import AuthCard from '../components/AuthCard'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const uid = params.get('uid') ?? ''
  const token = params.get('token') ?? ''
  const confirm = useConfirmPasswordReset()
  const [password, setPassword] = useState('')
  const [again, setAgain] = useState('')
  const mismatch = again !== '' && password !== again
  const error = confirm.error instanceof ApiError ? confirm.error : null

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (mismatch) return
    confirm.mutate({ uid, token, new_password: password, new_password_confirm: again })
  }

  if (!uid || !token) {
    return (
      <AuthCard title="Link not complete" subtitle="Open the link from your email again, or ask for a new one.">
        <Link to="/forgot-password" className="btn btn-primary">Get a new link</Link>
      </AuthCard>
    )
  }

  if (confirm.isSuccess) {
    return (
      <AuthCard title="Password changed" subtitle="You can log in with your new password now.">
        <Link to="/login" className="btn btn-primary">Log in</Link>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Choose a new password" subtitle="At least 8 characters, not too common.">
      <form onSubmit={onSubmit} className="form" noValidate>
        {error?.detail && (
          <p className="form-error" role="alert">
            {error.detail} <Link to="/forgot-password">Get a new link</Link>
          </p>
        )}
        <label className="field">
          <span>New password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" required autoFocus />
          {error?.field('new_password') && <small className="field-error">{error.field('new_password')}</small>}
        </label>
        <label className="field">
          <span>Retype new password</span>
          <input type="password" value={again} onChange={(e) => setAgain(e.target.value)} autoComplete="new-password" required
            aria-invalid={mismatch || undefined} />
          {(mismatch || error?.field('new_password_confirm')) && (
            <small className="field-error">{mismatch ? 'Passwords do not match.' : error?.field('new_password_confirm')}</small>
          )}
        </label>
        <button className="btn btn-primary btn-block" disabled={confirm.isPending || !password || mismatch}>
          {confirm.isPending ? 'Saving…' : 'Save new password'}
        </button>
      </form>
    </AuthCard>
  )
}
