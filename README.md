# StudyWebPlanner

[![CI](https://github.com/Smidge101/Student_planner/actions/workflows/ci.yml/badge.svg)](https://github.com/Smidge101/Student_planner/actions/workflows/ci.yml)
[![Live site](https://img.shields.io/badge/live-studywebplanner.onrender.com-7357c4)](https://studywebplanner.onrender.com)

A cozy, pastel student planner that turns schoolwork into a game. Add your classes and their
weekly times, track homework, quizzes and exams, plan your week on a calendar, focus with a
Pomodoro timer, and earn XP, levels and (sometimes hidden) badges as you get things done.

**[Open the live app →](https://studywebplanner.onrender.com)** and click **Try the demo**: you get
your own temporary account full of sample classes, tasks and badges. No sign-up needed.
*(The free server sleeps when idle, so the first load can take up to a minute.)*

![Dashboard with level, XP bar, badges, upcoming tasks and events](docs/screenshots/dashboard.jpg)

## Features

- **Classes:** colored class cards with weekly meeting times, each in its own color, grouped into semesters.
- **Tasks:** homework, quizzes and exams with due dates, notes and one-tap completion. Overdue work stands out.
- **Calendar:** month and week views. Class times repeat automatically for the semester; due dates and your own events (study sessions, clubs) appear alongside them.
- **XP, levels and badges:** 5 XP for homework, 10 for quizzes, 15 for exams, 20 for events. Eleven badges, six of them hidden until you discover them, with an "Achievement unlocked" popup.
- **Pomodoro timer:** custom focus/break lengths and sets (up to 6 hours), pause and resume, XP for every finished block and a bonus for finishing.
- **Reminder emails:** for upcoming due dates and events, sent at the time each student chooses: a default in Settings, overridable per task or event, and combined into one email.
- **Accounts:** sign-up with email confirmation, forgot password, change email/password, delete account.
- **Personalization:** light and dark mode with 8 accent colors, a display name, and the user's own time zone.
- **Help and privacy:** a guide, an in-app bug report form, and a plain-language privacy page.
- **One-click demo:** a fresh, isolated demo account per visitor that deletes itself after 24 hours.

| Calendar | Class page |
|---|---|
| ![Month calendar with classes, due dates and events](docs/screenshots/calendar.jpg) | ![Class page with add-work form and to-do list](docs/screenshots/class-page.jpg) |
| **Achievements** | **Pomodoro** |
| ![Achievements page with level, stats and locked, unlocked and hidden badges](docs/screenshots/achievements.jpg) | ![Pomodoro timer with focus/break settings and XP preview](docs/screenshots/pomodoro.jpg) |
| **Dark mode** | **Landing page** |
| ![Dashboard in dark mode with a pink accent](docs/screenshots/dashboard-dark.jpg) | ![Landing page with Get started and Try the demo](docs/screenshots/landing.jpg) |

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, TanStack Query, lucide icons, hand-written CSS (no UI framework) |
| Backend | Python 3.13, Django 5.2, Django REST Framework |
| Database | PostgreSQL |
| Email | Resend (SMTP) |
| Hosting | Render (web service + Postgres), deployed from a [`render.yaml`](render.yaml) Blueprint |
| Automation | GitHub Actions: tests on every push, and a 15-minute schedule for reminders |

```mermaid
flowchart LR
    B[Browser<br/>React + TypeScript] -->|"/api (JSON, session cookie + CSRF)"| D[Django + DRF<br/>Gunicorn on Render]
    D --> P[(PostgreSQL)]
    D -->|SMTP| R[Resend] --> I[Student inboxes]
    G[GitHub Actions<br/>every 15 min] -->|"POST /api/cron/send-reminders<br/>(secret token)"| D
    D -->|serves built React app| B
```

Django serves the built React app and the API from one address, so login uses ordinary
session cookies with CSRF protection: no tokens in `localStorage`, no cross-site setup.

## Engineering highlights

Things worth reading in the code:

- **Privacy by design.** Every student-data endpoint inherits one base view that scopes all
  queries to the logged-in user, so another user's id returns 404, not 403
  ([`planner/views.py`](backend/planner/views.py)). The Django admin shows only account basics
  (no password hashes, no classes or tasks), and even its "delete user" confirmation page shows
  counts instead of task titles ([`core/admin.py`](backend/core/admin.py)). Tests check all of this.
- **XP that can't be farmed.** XP is an append-only ledger rather than a stored total: completing
  twice awards once, un-checking adds a negative entry, and deleting a class keeps earned XP
  ([`planner/progress.py`](backend/planner/progress.py)). "In one sitting" badges count tasks
  that are *currently* complete, so toggling one task repeatedly unlocks nothing.
- **A Pomodoro timer the server can trust.** The browser keeps time with absolute timestamps
  (accurate in background tabs, survives reloads), but the server checks that enough real time
  has passed before it awards XP for a block. Pauses only add time, so they're always fine.
- **Reminder emails that never double-send.** The job writes a "sent" record inside the same
  transaction as the email, with a unique constraint, so overlapping runs can't email twice. Moving
  a deadline or changing a reminder time allows a fresh one
  ([`planner/reminders.py`](backend/planner/reminders.py)).
- **Hardened auth.** CSRF is enforced on login and signup too (DRF skips it for anonymous
  requests by default). Login, signup, password reset and demo creation are rate-limited. Reset
  requests answer the same way for unknown emails, and confirmation links are signed and tied to
  the exact address.
- **Safe demo accounts.** Each visitor gets an isolated account with no usable password, an
  undeliverable `.invalid` email, and email/password changes blocked, so it can't be used to send
  mail. It's deleted after 24 hours ([`core/demo.py`](backend/core/demo.py)).
- **Free-tier deployment.** Render's free plan has no shell and no free cron jobs, so the admin
  account is created from environment variables at build time and reminders are triggered by
  a GitHub Actions schedule calling a secret-protected endpoint (see [`DEPLOY.md`](DEPLOY.md)).

## Tests

**154 backend tests** cover the API, permissions between users, XP and badge rules, reminders,
email flows, demo accounts and production-only pieces. CI runs them against a real PostgreSQL
database, together with Django's deploy checks, a missing-migrations check, and the frontend's
lint and type-checked build ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

```bash
cd backend
python manage.py test
```

## Running it locally

**You'll need:** Python 3.13, Node.js 22 and PostgreSQL.

```bash
# 1. Backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp backend/.env.example backend/.env # then set DJANGO_SECRET_KEY, DJANGO_DEBUG=True and DB_PASSWORD
createdb studywebplanner             # or create the database in pgAdmin
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver           # http://127.0.0.1:8000

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev                          # http://localhost:5173 (forwards /api to Django)
```

In development, emails are printed in the `runserver` terminal instead of being sent.
To send reminders by hand: `python manage.py send_reminders`.

## Project structure

```
backend/
  config/      settings (env-driven), URLs, React app fallback
  core/        accounts: signup/login, settings, email, demo accounts, admin
  planner/     classes, tasks, events, semesters, XP, badges, Pomodoro, reminders
frontend/src/
  pages/       Dashboard, Classes, Calendar, Pomodoro, Achievements, Settings, Help, ...
  components/  layout, forms, dialogs, toasts, banners
docs/screenshots/
render.yaml    Render Blueprint      build.sh   build steps      DEPLOY.md   deploy guide
```

## Credits

Icons by [Lucide](https://lucide.dev) (ISC license). Font: [Nunito](https://fonts.google.com/specimen/Nunito)
(SIL Open Font License). All visuals are drawn with code; no images are used in the app.

Built by **Lauren Goff**, Computer Science student at Southern Illinois University Edwardsville ·
[LinkedIn](https://www.linkedin.com/in/lauren-goff020/) · [GitHub](https://github.com/Smidge101)
