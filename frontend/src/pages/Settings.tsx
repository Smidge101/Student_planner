import { Bell, CalendarRange, Moon, Palette, Plus, Shield, Sun, Trash2, User } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { ApiError } from '../api'
import {
  useChangeEmail,
  useChangePassword,
  useDeleteAccount,
  useMe,
  useResendVerification,
  useUpdateProfile,
} from '../auth'
import Modal, { ConfirmDialog } from '../components/Modal'
import { useDeleteTerm, useSaveTerm, useTerms } from '../queries'
import { EVENT_REMINDER_MINUTES, TASK_REMINDER_HOURS, hoursLabel, minutesLabel } from '../reminders'
import { PALETTE, PALETTE_KEYS } from '../theme'
import { useToast } from '../toast'
import type { Me, Term } from '../types'

const TABS = [
  { id: 'account', label: 'Account', icon: User },
  { id: 'appearance', label: 'Appearance', icon: Palette },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'semesters', label: 'Semesters', icon: CalendarRange },
  { id: 'privacy', label: 'Privacy', icon: Shield },
] as const
type TabId = (typeof TABS)[number]['id']


export default function Settings() {
  const { data: me } = useMe()
  const [params, setParams] = useSearchParams()
  const tab = (TABS.find((t) => t.id === params.get('tab'))?.id ?? 'account') as TabId

  if (!me) return null

  function onTabKey(e: React.KeyboardEvent, index: number) {
    // Arrow keys move between tabs, like a native tab strip.
    const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!step) return
    e.preventDefault()
    const next = TABS[(index + step + TABS.length) % TABS.length]
    setParams({ tab: next.id }, { replace: true })
    document.getElementById(`tab-${next.id}`)?.focus()
  }

  return (
    <div className="settings-page">
      <h1 className="page-title">Settings</h1>
      <div className="settings-tabs" role="tablist" aria-label="Settings sections">
        {TABS.map((t, i) => (
          <button
            key={t.id}
            id={`tab-${t.id}`}
            role="tab"
            aria-selected={tab === t.id}
            aria-controls={`panel-${t.id}`}
            tabIndex={tab === t.id ? 0 : -1}
            onClick={() => setParams({ tab: t.id }, { replace: true })}
            onKeyDown={(e) => onTabKey(e, i)}
          >
            <t.icon aria-hidden="true" /> {t.label}
          </button>
        ))}
      </div>
      <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`} className="settings-panel">
        {tab === 'account' && <AccountTab me={me} />}
        {tab === 'appearance' && <AppearanceTab me={me} />}
        {tab === 'notifications' && <NotificationsTab me={me} />}
        {tab === 'semesters' && <SemestersTab />}
        {tab === 'privacy' && <PrivacyTab />}
      </div>
    </div>
  )
}

function Section({ title, children, danger }: { title: string; children: ReactNode; danger?: boolean }) {
  return (
    <section className={`card panel settings-section${danger ? ' danger-zone' : ''}`}>
      <h2>{title}</h2>
      {children}
    </section>
  )
}

function fieldError(error: unknown, name: string) {
  return error instanceof ApiError ? error.field(name) : ''
}

// ---------- Account ----------

function AccountTab({ me }: { me: Me }) {
  if (me.profile.is_demo) {
    return (
      <div className="settings-grid">
        <NamesForm me={me} />
        <Section title="Email, password and deleting">
          <p className="muted">
            This is a demo account, so email, password and account deletion are turned off.
            It's deleted automatically 24 hours after you opened it.
          </p>
          <p className="muted small">Create your own free account (use the button at the top of the page) to keep your planner.</p>
        </Section>
      </div>
    )
  }
  return (
    <div className="settings-grid">
      <NamesForm me={me} />
      <EmailForm me={me} />
      <PasswordForm />
      <DeleteAccount />
    </div>
  )
}

function NamesForm({ me }: { me: Me }) {
  const update = useUpdateProfile()
  const toast = useToast()
  const [fullName, setFullName] = useState(me.full_name)
  const [displayName, setDisplayName] = useState(me.display_name === me.full_name.split(' ')[0] ? '' : me.display_name)

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    update.mutate(
      { full_name: fullName, display_name: displayName },
      { onSuccess: () => toast({ title: 'Name saved' }) },
    )
  }

  return (
    <Section title="Your name">
      <form className="form" onSubmit={onSubmit} noValidate>
        <label className="field">
          <span>Full name</span>
          <input value={fullName} onChange={(e) => setFullName(e.target.value)} maxLength={150} autoComplete="name" required />
          {fieldError(update.error, 'full_name') && <small className="field-error">{fieldError(update.error, 'full_name')}</small>}
        </label>
        <label className="field">
          <span>What should we call you? <span className="muted">(optional)</span></span>
          <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} maxLength={50} placeholder={me.full_name.split(' ')[0]} />
          <small className="field-hint">Shown as "Welcome back, {displayName.trim() || me.full_name.split(' ')[0] || me.username}!"</small>
        </label>
        <p className="muted small">Username: <strong>{me.username}</strong> (used to log in, can't be changed)</p>
        <button className="btn btn-primary" disabled={update.isPending || !fullName.trim()}>
          {update.isPending ? 'Saving…' : 'Save name'}
        </button>
      </form>
    </Section>
  )
}

function EmailForm({ me }: { me: Me }) {
  const change = useChangeEmail()
  const toast = useToast()
  const [email, setEmail] = useState(me.email)
  const [password, setPassword] = useState('')

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    change.mutate(
      { email, current_password: password },
      {
        onSuccess: () => {
          setPassword('')
          toast({ title: 'Email updated' })
        },
      },
    )
  }

  return (
    <Section title="Email">
      <EmailStatus me={me} />
      <form className="form" onSubmit={onSubmit} noValidate>
        {change.error instanceof ApiError && change.error.detail && <p className="form-error" role="alert">{change.error.detail}</p>}
        <label className="field">
          <span>Email address</span>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
          {fieldError(change.error, 'email') && <small className="field-error">{fieldError(change.error, 'email')}</small>}
        </label>
        <label className="field">
          <span>Current password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
          {fieldError(change.error, 'current_password') && <small className="field-error">{fieldError(change.error, 'current_password')}</small>}
        </label>
        <button className="btn btn-primary" disabled={change.isPending || !password || email.trim().toLowerCase() === me.email}>
          {change.isPending ? 'Saving…' : 'Update email'}
        </button>
      </form>
    </Section>
  )
}

function EmailStatus({ me }: { me: Me }) {
  const resend = useResendVerification()
  if (me.profile.email_verified) {
    return <p className="email-status ok">Confirmed: reminders can be sent to this address.</p>
  }
  return (
    <div className="email-status pending">
      <p>
        {resend.isSuccess
          ? resend.data.detail
          : resend.error instanceof ApiError && resend.error.detail
          ? resend.error.detail
          : 'Not confirmed yet. Check your inbox for our link.'}
      </p>
      {!resend.isSuccess && (
        <button className="btn btn-ghost btn-sm" onClick={() => resend.mutate()} disabled={resend.isPending}>
          {resend.isPending ? 'Sending…' : 'Resend link'}
        </button>
      )}
    </div>
  )
}

function PasswordForm() {
  const change = useChangePassword()
  const toast = useToast()
  const empty = { current_password: '', new_password: '', new_password_confirm: '' }
  const [form, setForm] = useState(empty)
  const mismatch = form.new_password_confirm !== '' && form.new_password !== form.new_password_confirm

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (mismatch) return
    change.mutate(form, {
      onSuccess: () => {
        setForm(empty)
        toast({ title: 'Password changed', text: 'Other devices have been logged out.' })
      },
    })
  }

  const fields = [
    { key: 'current_password', label: 'Current password', auto: 'current-password' },
    { key: 'new_password', label: 'New password', auto: 'new-password' },
    { key: 'new_password_confirm', label: 'Retype new password', auto: 'new-password' },
  ] as const

  return (
    <Section title="Password">
      <form className="form" onSubmit={onSubmit} noValidate>
        {change.error instanceof ApiError && change.error.detail && <p className="form-error" role="alert">{change.error.detail}</p>}
        {fields.map(({ key, label, auto }) => {
          const message = key === 'new_password_confirm' && mismatch ? 'Passwords do not match.' : fieldError(change.error, key)
          return (
            <label className="field" key={key}>
              <span>{label}</span>
              <input type="password" value={form[key]} autoComplete={auto} required aria-invalid={message ? true : undefined}
                onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))} />
              {message && <small className="field-error">{message}</small>}
            </label>
          )
        })}
        <button className="btn btn-primary" disabled={change.isPending || mismatch || Object.values(form).some((v) => !v)}>
          {change.isPending ? 'Saving…' : 'Change password'}
        </button>
        <p className="form-note">Forgot your current password? Log out and use <strong>Forgot your password?</strong> on the login page.</p>
      </form>
    </Section>
  )
}

function DeleteAccount() {
  const remove = useDeleteAccount()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    remove.mutate({ current_password: password }, { onSuccess: () => navigate('/', { replace: true }) })
  }

  return (
    <Section title="Delete account" danger>
      <p className="muted">
        This permanently deletes your account and everything in it: classes, tasks, events, XP and badges.
        It can't be undone.
      </p>
      <button className="btn btn-danger" onClick={() => setOpen(true)}>
        <Trash2 aria-hidden="true" /> Delete my account
      </button>
      {open && (
        <Modal title="Delete your account?" onClose={() => setOpen(false)} size="sm">
          <form className="form" onSubmit={onSubmit} noValidate>
            <p className="modal-body">Everything will be deleted right away. Enter your password to confirm.</p>
            <label className="field">
              <span>Password</span>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password" required data-autofocus />
              {fieldError(remove.error, 'current_password') && (
                <small className="field-error">{fieldError(remove.error, 'current_password')}</small>
              )}
            </label>
            {remove.error instanceof ApiError && remove.error.detail && <p className="form-error" role="alert">{remove.error.detail}</p>}
            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>Cancel</button>
              <button className="btn btn-danger" disabled={!password || remove.isPending}>
                {remove.isPending ? 'Deleting…' : 'Delete forever'}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </Section>
  )
}

// ---------- Appearance ----------

function AppearanceTab({ me }: { me: Me }) {
  const update = useUpdateProfile()
  return (
    <div className="settings-grid">
      <Section title="Theme">
        <div className="segmented" role="group" aria-label="Theme mode">
          <button aria-pressed={me.profile.theme_mode === 'light'} onClick={() => update.mutate({ theme_mode: 'light' })}>
            <Sun aria-hidden="true" /> Light
          </button>
          <button aria-pressed={me.profile.theme_mode === 'dark'} onClick={() => update.mutate({ theme_mode: 'dark' })}>
            <Moon aria-hidden="true" /> Dark
          </button>
        </div>
      </Section>
      <Section title="Color">
        <p className="muted small">Used for buttons, highlights and the page background.</p>
        <div className="swatches swatches-wide" role="radiogroup" aria-label="Accent color">
          {PALETTE_KEYS.map((key) => (
            <button
              key={key}
              role="radio"
              aria-checked={me.profile.accent_color === key}
              aria-label={PALETTE[key].label}
              title={PALETTE[key].label}
              className="swatch"
              style={{ background: PALETTE[key].hex }}
              onClick={() => update.mutate({ accent_color: key })}
            />
          ))}
        </div>
      </Section>
      {update.isError && <p className="form-error" role="alert">Couldn't save that. Try again.</p>}
    </div>
  )
}

// ---------- Notifications ----------

function NotificationsTab({ me }: { me: Me }) {
  const update = useUpdateProfile()
  const toast = useToast()
  const save = (data: Parameters<typeof update.mutate>[0]) =>
    update.mutate(data, { onSuccess: () => toast({ title: 'Notification settings saved' }) })

  return (
    <div className="settings-grid">
      <Section title="Due-date reminders">
        <label className="check">
          <input type="checkbox" checked={me.profile.email_reminders} onChange={(e) => save({ email_reminders: e.target.checked })} />
          <span>Email me before tasks are due</span>
        </label>
        <label className="field">
          <span>Remind me by default</span>
          <select
            value={me.profile.reminder_hours_before}
            disabled={!me.profile.email_reminders}
            onChange={(e) => save({ reminder_hours_before: Number(e.target.value) })}
          >
            {TASK_REMINDER_HOURS.map((h) => <option key={h} value={h}>{hoursLabel(h)} before</option>)}
          </select>
        </label>
        <p className="muted small">You can pick a different time for any single task when you add or edit it, like 2 days before an exam.</p>
      </Section>
      <Section title="Event reminders">
        <label className="check">
          <input type="checkbox" checked={me.profile.event_reminders} onChange={(e) => save({ event_reminders: e.target.checked })} />
          <span>Email me before calendar events start</span>
        </label>
        <label className="field">
          <span>Remind me by default</span>
          <select
            value={me.profile.event_reminder_minutes_before}
            disabled={!me.profile.event_reminders}
            onChange={(e) => save({ event_reminder_minutes_before: Number(e.target.value) })}
          >
            {EVENT_REMINDER_MINUTES.map((m) => <option key={m} value={m}>{minutesLabel(m)} before</option>)}
          </select>
        </label>
        <p className="muted small">For events you add to your calendar, like study sessions or club meetings. You can pick a different time for any single event when you add or edit it.</p>
      </Section>
      <Section title="Where reminders go">
        {me.profile.is_demo && (
          <p className="email-status pending">Demo accounts never get emails, so you can try these settings safely.</p>
        )}
        <p className="muted small">
          Reminder emails go to <strong>{me.profile.is_demo ? 'your own account\'s email' : me.email}</strong>
          {me.profile.email_verified ? '.' : ' once you confirm it (see Settings → Account).'}
          {' '}Tasks and events that come up at the same time arrive in one email.
        </p>
        <p className="muted small">Times use your time zone: <strong>{me.profile.timezone}</strong>.</p>
      </Section>
    </div>
  )
}

// ---------- Semesters ----------

function SemestersTab() {
  const terms = useTerms()
  const [editing, setEditing] = useState<Term | 'new' | null>(null)
  const [deleting, setDeleting] = useState<Term | null>(null)
  const remove = useDeleteTerm()

  return (
    <div className="settings-grid">
      <Section title="Semesters">
        <p className="muted small">
          Put classes in a semester so their weekly times only show on the calendar between its start and end dates.
        </p>
        {terms.data?.length === 0 && <p className="empty">No semesters yet.</p>}
        <ul className="term-list">
          {terms.data?.map((t) => (
            <li key={t.id}>
              <div>
                <p className="item-title">{t.name}</p>
                <p className="muted small">{formatDate(t.start_date)} – {formatDate(t.end_date)}</p>
              </div>
              <div className="row-actions">
                <button className="btn btn-ghost btn-sm" onClick={() => setEditing(t)}>Edit</button>
                <button className="icon-button" aria-label={`Delete ${t.name}`} onClick={() => setDeleting(t)}>
                  <Trash2 aria-hidden="true" />
                </button>
              </div>
            </li>
          ))}
        </ul>
        <button className="btn btn-primary btn-sm add-row" onClick={() => setEditing('new')}>
          <Plus aria-hidden="true" /> Add semester
        </button>
        <p className="muted small">Then pick the semester when you add or edit a class.</p>
      </Section>

      {editing && (
        <Modal title={editing === 'new' ? 'Add a semester' : `Edit ${editing.name}`} onClose={() => setEditing(null)} size="sm">
          <TermForm term={editing === 'new' ? undefined : editing} onDone={() => setEditing(null)} />
        </Modal>
      )}
      {deleting && (
        <ConfirmDialog
          title={`Delete ${deleting.name}?`}
          message={<p>Its classes stay; they just won't belong to a semester anymore.</p>}
          confirmLabel="Delete semester"
          pending={remove.isPending}
          onClose={() => setDeleting(null)}
          onConfirm={() => remove.mutate(deleting.id, { onSuccess: () => setDeleting(null) })}
        />
      )}
    </div>
  )
}

function TermForm({ term, onDone }: { term?: Term; onDone: () => void }) {
  const save = useSaveTerm()
  const [name, setName] = useState(term?.name ?? '')
  const [start, setStart] = useState(term?.start_date ?? '')
  const [end, setEnd] = useState(term?.end_date ?? '')
  const backwards = start !== '' && end !== '' && end < start

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (backwards) return
    save.mutate({ id: term?.id, data: { name, start_date: start, end_date: end } }, { onSuccess: onDone })
  }

  return (
    <form className="form modal-form" onSubmit={onSubmit} noValidate>
      <label className="field">
        <span>Name</span>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Fall 2026" maxLength={50} required data-autofocus />
        {fieldError(save.error, 'name') && <small className="field-error">{fieldError(save.error, 'name')}</small>}
      </label>
      <label className="field">
        <span>First day</span>
        <input type="date" value={start} onChange={(e) => setStart(e.target.value)} required />
      </label>
      <label className="field">
        <span>Last day</span>
        <input type="date" value={end} onChange={(e) => setEnd(e.target.value)} required aria-invalid={backwards || undefined} />
        {(backwards || fieldError(save.error, 'end_date')) && (
          <small className="field-error">{backwards ? 'Must be after the first day.' : fieldError(save.error, 'end_date')}</small>
        )}
      </label>
      <button className="btn btn-primary btn-block" disabled={save.isPending || !name.trim() || !start || !end || backwards}>
        {save.isPending ? 'Saving…' : term ? 'Save changes' : 'Add semester'}
      </button>
    </form>
  )
}

const dateFormat = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
function formatDate(iso: string) {
  const [y, m, d] = iso.split('-').map(Number)
  return dateFormat.format(new Date(y, m - 1, d))
}

// ---------- Privacy ----------

function PrivacyTab() {
  return (
    <div className="settings-grid">
      <Section title="Your data">
        <ul className="privacy-points">
          <li>Your classes, tasks, events, XP and badges are visible only to you.</li>
          <li>The site owner can see that your account exists (username, name, email, sign-up date) and can delete it, nothing else.</li>
          <li>Your password is stored only as a secure hash. Nobody, including the owner, can read it.</li>
          <li>Deleting your account removes all of your data right away.</li>
        </ul>
        <Link to="/privacy" className="btn btn-ghost btn-sm">Read the full privacy page</Link>
      </Section>
      <Section title="About">
        <p className="muted">StudyWebPlanner version <strong>{__APP_VERSION__}</strong></p>
        <p className="muted small">Found a bug? <Link to="/help">Tell us on the Help page.</Link></p>
      </Section>
    </div>
  )
}
