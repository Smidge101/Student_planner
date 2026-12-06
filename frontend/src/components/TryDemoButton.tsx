import { Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { ApiError } from '../api'
import { useStartDemo } from '../auth'

/** One click into a temporary demo account full of sample data. */
export default function TryDemoButton({ className = 'btn btn-ghost btn-lg' }: { className?: string }) {
  const start = useStartDemo()
  const navigate = useNavigate()
  const error = start.error instanceof ApiError ? start.error.detail : start.isError ? "Couldn't start the demo." : ''

  return (
    <>
      <button
        type="button"
        className={className}
        disabled={start.isPending}
        onClick={() => start.mutate(undefined, { onSuccess: () => navigate('/dashboard', { replace: true }) })}
      >
        <Sparkles aria-hidden="true" /> {start.isPending ? 'Setting up your demo…' : 'Try the demo'}
      </button>
      {error && <p className="form-error demo-error" role="alert">{error}</p>}
    </>
  )
}
