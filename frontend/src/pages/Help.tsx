import { BookOpen, CalendarDays, Map as MapIcon, Send, Settings, Timer, Trophy } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../api'
import { startTour } from '../tour'
import { useMyReports, useSendReport } from '../queries'
import { useToast } from '../toast'
import type { ReportKind } from '../types'

const GUIDES = [
  {
    icon: BookOpen,
    title: 'Classes and tasks',
    body: (
      <>
        <p>Go to <Link to="/classes">Classes</Link> and press <strong>Add class</strong>. Give it a name, a color and its weekly meeting times.</p>
        <p>Open a class to add homework, quizzes and exams with due dates. Tick the circle when you finish one to earn XP. Unticking takes the XP back.</p>
        <p>Deleting a class also deletes its tasks and events, but you keep the XP you already earned.</p>
      </>
    ),
  },
  {
    icon: CalendarDays,
    title: 'Calendar',
    body: (
      <>
        <p>The <Link to="/calendar">Calendar</Link> shows your class times every week, your due dates, and your own events. Switch between month and week view at the top.</p>
        <p>Click a day number (or the + in week view) to add an event like a study session or club meeting. Click an event to mark it done for 20 XP, edit it, or delete it.</p>
      </>
    ),
  },
  {
    icon: Timer,
    title: 'Pomodoro timer',
    body: (
      <>
        <p>On <Link to="/pomodoro">Pomodoro</Link>, choose focus and break lengths and how many sets, then press Start. You can pause anytime.</p>
        <p>Every finished focus block earns XP, and finishing the whole session adds a bonus. Stopping early keeps the XP from finished blocks.</p>
      </>
    ),
  },
  {
    icon: Trophy,
    title: 'XP, levels and badges',
    body: (
      <>
        <p>Homework is worth 5 XP, quizzes 10, exams 15 and events 20. Your level and progress show on the dashboard.</p>
        <p>See every badge on the <Link to="/achievements">Achievements</Link> page. Some are hidden until you find them!</p>
      </>
    ),
  },
  {
    icon: Settings,
    title: 'Settings',
    body: (
      <p>In <Link to="/settings">Settings</Link> you can change your name, email and password, switch light or dark mode, pick a color, set up semesters, and delete your account.</p>
    ),
  },
]

const KIND_LABELS: Record<ReportKind, string> = {
  bug: 'Something is broken',
  question: 'I have a question',
  idea: 'I have an idea',
}

export default function Help() {
  return (
    <div className="help-page">
      <div className="page-head">
        <h1 className="page-title">Help</h1>
        <button className="btn btn-ghost" onClick={startTour}>
          <MapIcon aria-hidden="true" /> Replay the tour
        </button>
      </div>
      <div className="help-layout">
        <section className="card panel" aria-labelledby="guide-heading">
          <h2 id="guide-heading">How StudyWebPlanner works</h2>
          <div className="guide-list">
            {GUIDES.map(({ icon: Icon, title, body }, i) => (
              <details key={title} open={i === 0}>
                <summary><Icon aria-hidden="true" /> {title}</summary>
                <div className="guide-body">{body}</div>
              </details>
            ))}
          </div>
        </section>
        <ReportForm />
      </div>
    </div>
  )
}

function ReportForm() {
  const send = useSendReport()
  const reports = useMyReports()
  const toast = useToast()
  const [kind, setKind] = useState<ReportKind>('bug')
  const [message, setMessage] = useState('')
  const [page, setPage] = useState('')
  const error = send.error instanceof ApiError ? send.error : null

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    send.mutate(
      { kind, message, page },
      {
        onSuccess: () => {
          setMessage('')
          setPage('')
          toast({ title: 'Thanks! Your message was sent.' })
        },
      },
    )
  }

  return (
    <section className="card panel" aria-labelledby="report-heading">
      <h2 id="report-heading">Report a bug or ask a question</h2>
      <p className="muted small">Your message goes to the creator of StudyWebPlanner.</p>
      <form className="form" onSubmit={onSubmit} noValidate>
        {error?.detail && <p className="form-error" role="alert">{error.detail}</p>}
        <label className="field">
          <span>What's this about?</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as ReportKind)}>
            {Object.entries(KIND_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="field">
          <span>Which page? <span className="muted">(optional)</span></span>
          <input value={page} onChange={(e) => setPage(e.target.value)} maxLength={200} placeholder="e.g. Calendar" />
        </label>
        <label className="field">
          <span>Message</span>
          <textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={5} maxLength={4000} required
            placeholder="What happened, and what did you expect?" />
          {error?.field('message') && <small className="field-error">{error.field('message')}</small>}
        </label>
        <button className="btn btn-primary" disabled={send.isPending || message.trim().length < 10}>
          <Send aria-hidden="true" /> {send.isPending ? 'Sending…' : 'Send'}
        </button>
      </form>
      {reports.data && reports.data.length > 0 && (
        <div className="sent-reports">
          <h3>You've sent</h3>
          <ul>
            {reports.data.slice(0, 5).map((r) => (
              <li key={r.id}>
                <span className="muted small">{new Date(r.created_at).toLocaleDateString()} · {KIND_LABELS[r.kind]}</span>
                <p>{r.message}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
