import { MessageCircleHeart, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'

import { ApiError, api } from '../api'
import { useLogout, useMe } from '../auth'
import Modal from './Modal'

const SENT_KEY = 'studywebplanner:demo-feedback-sent'
const CHOICES = [
  { value: 'yes', label: "Yes, I'd use it" },
  { value: 'maybe', label: 'Maybe' },
  { value: 'no', label: 'Not for me' },
] as const
type Choice = (typeof CHOICES)[number]['value']

/** Shown on every page of a demo account, with a "Would you use this?" button. */
export default function DemoBanner() {
  const { data: me } = useMe()
  const logout = useLogout()
  const navigate = useNavigate()
  const [asking, setAsking] = useState(false)
  const [sent, setSent] = useState(() => {
    try { return sessionStorage.getItem(SENT_KEY) === '1' } catch { return false }
  })
  if (!me?.profile.is_demo) return null

  function markSent() {
    setSent(true)
    try { sessionStorage.setItem(SENT_KEY, '1') } catch { /* ignore */ }
  }

  return (
    <div className="demo-banner" role="status">
      <Sparkles aria-hidden="true" />
      <p>
        <strong>You're exploring a demo</strong> with sample classes, tasks and badges. Try anything; it's
        deleted after 24 hours.
      </p>
      {sent ? (
        <span className="demo-thanks">Thanks for your feedback! 💜</span>
      ) : (
        <button className="btn btn-ghost btn-sm" onClick={() => setAsking(true)}>
          <MessageCircleHeart aria-hidden="true" /> Would you use this?
        </button>
      )}
      <button
        className="btn btn-primary btn-sm"
        disabled={logout.isPending}
        onClick={() => logout.mutate(undefined, { onSuccess: () => navigate('/signup', { replace: true }) })}
      >
        Create my own account
      </button>
      {asking && (
        <Modal title="Would you use StudyWebPlanner?" onClose={() => setAsking(false)} size="sm">
          <FeedbackForm
            onDone={() => {
              markSent()
              setAsking(false)
            }}
          />
        </Modal>
      )}
    </div>
  )
}

function FeedbackForm({ onDone }: { onDone: () => void }) {
  const [choice, setChoice] = useState<Choice | null>(null)
  const [comment, setComment] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (!choice) return
    setSending(true)
    setError('')
    try {
      await api('/feedback/', 'POST', { would_use: choice, comment })
      onDone()
    } catch (e) {
      setError(e instanceof ApiError && e.detail ? e.detail : "Couldn't send. Please try again.")
      setSending(false)
    }
  }

  return (
    <form className="form modal-form" onSubmit={onSubmit} noValidate>
      <p className="muted">Be honest: it helps me decide what to build next.</p>
      <div className="choice-group" role="radiogroup" aria-label="Would you use it?">
        {CHOICES.map((c) => (
          <button
            key={c.value}
            type="button"
            role="radio"
            aria-checked={choice === c.value}
            className="choice"
            data-autofocus={c.value === 'yes' ? true : undefined}
            onClick={() => setChoice(c.value)}
          >
            {c.label}
          </button>
        ))}
      </div>
      <label className="field">
        <span>What did you like, or what's missing? <span className="muted">(optional)</span></span>
        <textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={3} maxLength={2000} />
      </label>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="btn btn-primary btn-block" disabled={!choice || sending}>
        {sending ? 'Sending…' : 'Send feedback'}
      </button>
    </form>
  )
}
