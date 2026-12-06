import { MailWarning, X } from 'lucide-react'
import { useState } from 'react'

import { ApiError } from '../api'
import { useMe, useResendVerification } from '../auth'

const DISMISS_KEY = 'studywebplanner:verify-banner-dismissed'

/** Reminds users with an unconfirmed email that reminders need a confirmed one. */
export default function VerifyBanner() {
  const { data: me } = useMe()
  const resend = useResendVerification()
  const [dismissed, setDismissed] = useState(() => {
    try { return sessionStorage.getItem(DISMISS_KEY) === '1' } catch { return false }
  })

  if (!me || me.profile.email_verified || me.profile.is_demo || dismissed) return null

  return (
    <div className="verify-banner" role="status">
      <MailWarning aria-hidden="true" />
      <p>
        {resend.isSuccess
          ? resend.data.detail
          : resend.error instanceof ApiError && resend.error.detail
          ? resend.error.detail
          : <>Confirm <strong>{me.email}</strong> to get due-date reminders. Check your inbox for our link.</>}
      </p>
      {!resend.isSuccess && (
        <button className="btn btn-ghost btn-sm" onClick={() => resend.mutate()} disabled={resend.isPending}>
          {resend.isPending ? 'Sending…' : 'Resend link'}
        </button>
      )}
      <button
        className="icon-button"
        aria-label="Hide this message"
        onClick={() => {
          setDismissed(true)
          try { sessionStorage.setItem(DISMISS_KEY, '1') } catch { /* ignore */ }
        }}
      >
        <X aria-hidden="true" />
      </button>
    </div>
  )
}
