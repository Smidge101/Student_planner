import { Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { useLogout, useMe } from '../auth'

/** Shown on every page of a demo account. */
export default function DemoBanner() {
  const { data: me } = useMe()
  const logout = useLogout()
  const navigate = useNavigate()
  if (!me?.profile.is_demo) return null

  return (
    <div className="demo-banner" role="status">
      <Sparkles aria-hidden="true" />
      <p>
        <strong>You're exploring a demo</strong> with sample classes, tasks and badges. Try anything; it's
        deleted after 24 hours.
      </p>
      <button
        className="btn btn-primary btn-sm"
        disabled={logout.isPending}
        onClick={() => logout.mutate(undefined, { onSuccess: () => navigate('/signup', { replace: true }) })}
      >
        Create my own account
      </button>
    </div>
  )
}
