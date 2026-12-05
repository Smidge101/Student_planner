# Deploying StudyWebPlanner to Render

The app deploys as **one Render web service** (Django serving the API, the
admin and the built React app) plus **one Postgres database**, both created
from [`render.yaml`](render.yaml). Due-date reminders are sent by a free
GitHub Actions schedule.

## What happens on each deploy

[`build.sh`](build.sh) installs Python packages, builds the React app
(`frontend/dist`), collects the admin's static files, runs database
migrations, creates the cache table used for login rate limits, and creates
your admin account if it doesn't exist yet. Render then starts Gunicorn.

## First deploy

1. **Push your latest code** to GitHub (`main`).
2. **Resend** (for email): create an account at resend.com and an API key.
   Keep it somewhere safe; it goes into Render only, never into the code.
3. On **Render**: *New → Blueprint*, pick the `Student_planner` repository.
   Render reads `render.yaml` and asks for these values:

   | Variable | What to enter |
   |---|---|
   | `DJANGO_SUPERUSER_USERNAME` | The username for your admin account |
   | `DJANGO_SUPERUSER_EMAIL` | Your email |
   | `DJANGO_SUPERUSER_PASSWORD` | A strong password (only used to create the account the first time) |
   | `EMAIL_HOST_PASSWORD` | Your Resend API key |
   | `DEFAULT_FROM_EMAIL` | `StudyWebPlanner <onboarding@resend.dev>` until you add your own domain in Resend |
   | `REPORTS_EMAIL` | Where Help-page reports should be emailed (or leave empty) |

   Everything else (database URL, secret key, versions, email server) is set
   by the Blueprint. Click **Apply**. The first build takes a few minutes.
4. Open the address Render shows (`https://studywebplanner.onrender.com` or
   similar). Sign up, and log in to `/admin/` with your admin account.

## Reminders (free)

1. In Render, open the web service → *Environment* and copy the value of
   `CRON_SECRET` (Render generated it).
2. On GitHub: repository → *Settings → Secrets and variables → Actions* →
   *New repository secret*, twice:
   - `APP_URL` = your Render address, e.g. `https://studywebplanner.onrender.com` (no slash at the end)
   - `CRON_SECRET` = the value you copied
3. *Actions* tab → **Send reminders** → *Run workflow* to test it. A green
   check means the app answered.

The schedule also keeps the free web service from sleeping (Render puts free
services to sleep after 15 idle minutes). Note: GitHub pauses scheduled
workflows in repositories with no activity for 60 days; pushing any commit
turns it back on.

## Free plan limits to know

- **The free database expires 30 days after it's created** (then a 14-day
  grace period before deletion). Upgrade it in Render before then to keep data.
- No shell access on free services, which is why the build creates the admin
  account from environment variables.
- Render blocks outgoing email ports 25, 465 and 587 on free services, so the
  Blueprint uses Resend's port **2587**. If emails fail (check *Logs*), that
  port may be blocked too; upgrading the service removes the limit.
- Until you verify a domain in Resend, emails from `onboarding@resend.dev`
  can only be delivered to your own Resend account's address.

## Adding a domain later

1. Buy one (Cloudflare or Namecheap; skip hosting add-ons).
2. Render: web service → *Settings → Custom Domains*, follow the DNS steps.
   Add the domain to `DJANGO_ALLOWED_HOSTS` and
   `DJANGO_CSRF_TRUSTED_ORIGINS` (`https://yourdomain.com`), and set
   `FRONTEND_URL`/`BACKEND_URL` to `https://yourdomain.com`.
3. Resend: *Domains → Add domain*, add its DNS records, then change
   `DEFAULT_FROM_EMAIL` to e.g. `StudyWebPlanner <hello@yourdomain.com>`.
4. Update the `APP_URL` GitHub secret.

## Updating the app

Push to `main`; Render rebuilds and redeploys automatically.
