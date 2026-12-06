import { Link } from 'react-router-dom'

import { useMe } from '../auth'
import Logo from '../components/Logo'

/** Public page: readable before signing up and from Settings. */
export default function Privacy() {
  const { data: me } = useMe()
  return (
    <div className="privacy-page">
      <header className="landing-nav">
        <Link to={me ? '/dashboard' : '/'} aria-label="StudyWebPlanner home"><Logo /></Link>
        <Link to={me ? '/settings?tab=privacy' : '/signup'} className="btn btn-ghost">
          {me ? 'Back to settings' : 'Sign up'}
        </Link>
      </header>
      <main className="card privacy-card">
        <h1>Privacy</h1>
        <p className="muted">Plain-language summary of what StudyWebPlanner stores and who can see it.</p>

        <h2>What we store</h2>
        <ul>
          <li><strong>Your account:</strong> username, full name, email address, and a secure hash of your password (never the password itself).</li>
          <li><strong>Your planner:</strong> classes, meeting times, tasks, calendar events, semesters, Pomodoro sessions, XP and badges.</li>
          <li><strong>Your settings:</strong> display name, theme, color, time zone and notification choices.</li>
          <li><strong>Messages you send</strong> from the Help page, and from the welcome page's contact form, including the name and email you type there so the owner can reply.</li>
        </ul>

        <h2>Who can see it</h2>
        <ul>
          <li><strong>Only you</strong> can see your classes, tasks, events, XP and badges. Every request is checked so one account can never read another's data.</li>
          <li>The <strong>site owner</strong> can see that your account exists (username, name, email, sign-up and last login dates) and can delete it. The owner's admin tools don't show your planner at all.</li>
          <li>The site owner can read messages you send from the Help page or the contact form, since they're addressed to them.</li>
          <li>Nothing is sold or shared with advertisers. There are no ads or tracking scripts.</li>
        </ul>

        <h2>Email</h2>
        <p>Your email is used for your account and, if you turn them on, due-date reminders. You can turn reminders off anytime in Settings.</p>

        <h2>Deleting your data</h2>
        <p>Settings → Account → <strong>Delete account</strong> removes your account and everything in it immediately. Help-page messages you already sent stay with the owner, without your name attached.</p>

        <h2>Cookies</h2>
        <p>StudyWebPlanner uses only the cookies it needs to keep you logged in and to protect forms from forgery. Your timer and display preferences are saved in your browser.</p>

        <p className="muted small">Version {__APP_VERSION__}</p>
      </main>
    </div>
  )
}
