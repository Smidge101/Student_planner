import { Bug, Code, ExternalLink, Mail, Send } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { ApiError, api } from '../api'
import Logo from '../components/Logo'
import TryDemoButton from '../components/TryDemoButton'
import { CREATOR, SOURCE_CODE_URL } from '../siteContent'

const FEATURES = [
  {
    image: '/screenshots/class-page.jpg',
    alt: 'A class page with its weekly times, an add-work form and a to-do list',
    title: 'Classes and assignments',
    text: 'Add each class with its color and weekly meeting times. Open a class to add homework, quizzes and exams with due dates, then tick them off as you finish.',
    points: ['Overdue work stands out', 'Pick your own reminder for big exams'],
  },
  {
    image: '/screenshots/calendar.jpg',
    alt: 'A month calendar showing classes, due dates and events in class colors',
    title: 'A calendar that fills itself in',
    text: 'Class times repeat every week of your semester, and due dates appear automatically. Add your own study sessions, clubs and appointments on top.',
    points: ['Month and week views', 'Reminder emails before events start'],
  },
  {
    image: '/screenshots/achievements.jpg',
    alt: 'The achievements page with a level star, stats and locked, unlocked and hidden badges',
    title: 'Level up as you get work done',
    text: 'Every finished task, event and focus session earns XP. Watch your level climb and unlock badges, including a few secret ones you have to discover.',
    points: ['Homework 5 XP, quizzes 10, exams 15, events 20', '11 badges, 6 of them hidden'],
  },
  {
    image: '/screenshots/pomodoro.jpg',
    alt: 'The Pomodoro timer with focus and break settings and an XP preview',
    title: 'Pomodoro focus timer',
    text: 'Pick your focus and break lengths and how many sets, up to six hours. Pause anytime; every finished block earns XP, and finishing the whole session adds a bonus.',
    points: ['Keeps time even in a background tab', 'Longer sessions earn more'],
  },
  {
    image: '/screenshots/dashboard-dark.jpg',
    alt: 'The dashboard in dark mode with a pink accent color',
    title: 'Make it yours',
    text: 'Light or dark mode, eight pastel accent colors, your own display name, and reminders that follow your time zone.',
    points: ['Your data is visible only to you', 'Delete your account anytime'],
  },
]

export default function Landing() {
  return (
    <div className="landing">
      <header className="landing-nav">
        <Logo />
        <nav aria-label="Main">
          <a href="#features" className="nav-anchor">Features</a>
          {CREATOR.name && <a href="#about" className="nav-anchor">About</a>}
          <a href="#contact" className="nav-anchor">Contact</a>
          <Link to="/login" className="btn btn-ghost">Log in</Link>
          <Link to="/signup" className="btn btn-primary">Sign up</Link>
        </nav>
      </header>

      <main>
        <section className="hero">
          <h1>Plan. Study. Achieve.</h1>
          <p>
            Your all-in-one student planner to stay organized, track your progress,
            and level up as you get work done.
          </p>
          <div className="hero-actions">
            <Link to="/signup" className="btn btn-primary btn-lg">Get started</Link>
            <TryDemoButton />
          </div>
          <p className="hero-note">
            Just looking? The demo opens a sample student's planner, no sign-up needed.{' '}
            <Link to="/login">I have an account</Link>
          </p>
          <figure className="hero-shot">
            <img
              src="/screenshots/dashboard.jpg"
              alt="The StudyWebPlanner dashboard: level and XP bar, badges, upcoming tasks and events"
              width={800}
              height={500}
            />
          </figure>
        </section>

        <section id="features" className="showcase" aria-labelledby="features-heading">
          <h2 id="features-heading">What's inside</h2>
          {FEATURES.map((f, i) => (
            <article key={f.title} className={`showcase-row${i % 2 ? ' flip' : ''}`}>
              <img src={f.image} alt={f.alt} loading="lazy" width={800} height={500} />
              <div className="showcase-text">
                <h3>{f.title}</h3>
                <p>{f.text}</p>
                <ul>
                  {f.points.map((p) => <li key={p}>{p}</li>)}
                </ul>
              </div>
            </article>
          ))}
        </section>

        {CREATOR.name && <AboutCreator />}

        <section id="contact" className="contact-section" aria-labelledby="contact-heading">
          <ContactForm />
          <div className="card bug-card">
            <Bug aria-hidden="true" />
            <h2>Report a bug</h2>
            <p className="muted">
              Found something broken? Logged-in users can use the <strong>Help</strong> page.
              Otherwise, use the contact form and say what happened.
            </p>
            <Link to="/login" className="btn btn-ghost btn-sm">Log in to report</Link>
          </div>
        </section>
      </main>

      <footer className="landing-footer muted">
        © {new Date().getFullYear()} StudyWebPlanner · <Link to="/privacy">Privacy</Link> ·{' '}
        <a href={SOURCE_CODE_URL} target="_blank" rel="noreferrer">Source code</a>
      </footer>
    </div>
  )
}

function AboutCreator() {
  const initials = CREATOR.name.split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase()
  return (
    <section id="about" className="card about-section" aria-labelledby="about-heading">
      {CREATOR.photo ? (
        <img className="about-photo" src={CREATOR.photo} alt={CREATOR.name} width={160} height={160} />
      ) : (
        <span className="about-photo about-initials" aria-hidden="true">{initials}</span>
      )}
      <div>
        <h2 id="about-heading">About the creator</h2>
        <p className="about-hi">Hi! I'm {CREATOR.name}.</p>
        {CREATOR.tagline && <p className="muted">{CREATOR.tagline}</p>}
        {CREATOR.bio.map((p) => <p key={p}>{p}</p>)}
        <div className="about-links">
          {CREATOR.linkedin && (
            <a className="btn btn-ghost btn-sm" href={CREATOR.linkedin} target="_blank" rel="noreferrer">
              <ExternalLink aria-hidden="true" /> LinkedIn
            </a>
          )}
          {CREATOR.github && (
            <a className="btn btn-ghost btn-sm" href={CREATOR.github} target="_blank" rel="noreferrer">
              <Code aria-hidden="true" /> GitHub
            </a>
          )}
        </div>
      </div>
    </section>
  )
}

function ContactForm() {
  const [form, setForm] = useState({ name: '', email: '', message: '', website: '' })
  const [state, setState] = useState<{ sending: boolean; done?: string; error?: ApiError | Error }>({ sending: false })
  const apiError = state.error instanceof ApiError ? state.error : null

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setState({ sending: true })
    try {
      const result = await api<{ detail: string }>('/contact/', 'POST', form)
      setState({ sending: false, done: result.detail })
      setForm({ name: '', email: '', message: '', website: '' })
    } catch (error) {
      setState({ sending: false, error: error as Error })
    }
  }

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }))

  return (
    <div className="card contact-card">
      <h2 id="contact-heading"><Mail aria-hidden="true" /> Contact me</h2>
      <p className="muted">Have a question, a suggestion or an opportunity? I'd love to hear from you.</p>
      {state.done ? (
        <p className="email-status ok" role="status">{state.done}</p>
      ) : (
        <form className="form" onSubmit={onSubmit} noValidate>
          {state.error && (
            <p className="form-error" role="alert">
              {apiError?.detail || (apiError ? 'Please check the fields below.' : "Couldn't send. Please try again.")}
            </p>
          )}
          <label className="field">
            <span>Your name</span>
            <input value={form.name} onChange={set('name')} autoComplete="name" maxLength={100} required />
            {apiError?.field('name') && <small className="field-error">{apiError.field('name')}</small>}
          </label>
          <label className="field">
            <span>Your email</span>
            <input type="email" value={form.email} onChange={set('email')} autoComplete="email" required />
            {apiError?.field('email') && <small className="field-error">{apiError.field('email')}</small>}
          </label>
          {/* Hidden from people; spam bots fill it in and their message is dropped. */}
          <label className="honeypot" aria-hidden="true">
            Website <input tabIndex={-1} autoComplete="off" value={form.website} onChange={set('website')} />
          </label>
          <label className="field">
            <span>Message</span>
            <textarea value={form.message} onChange={set('message')} rows={4} maxLength={4000} required />
            {apiError?.field('message') && <small className="field-error">{apiError.field('message')}</small>}
          </label>
          <button
            className="btn btn-primary"
            disabled={state.sending || !form.name.trim() || !form.email.includes('@') || form.message.trim().length < 10}
          >
            <Send aria-hidden="true" /> {state.sending ? 'Sending…' : 'Send message'}
          </button>
          <p className="form-note">Your email is only used to reply to you.</p>
        </form>
      )}
    </div>
  )
}
