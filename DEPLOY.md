# Deploying for free: Render + Neon

This setup is for one administrator using the system over a long period, at no cost.

| Part | Service | Free plan |
|------|---------|-----------|
| Website + API | [Render](https://render.com) web service (Docker) | Sleeps after 15 minutes without use; the next visit takes about 1 minute to wake up. |
| Database | [Neon](https://neon.tech) PostgreSQL | 1 GB storage (this system needs a few MB). Data is kept; the database itself sleeps when idle and wakes in about a second. |

Free plans can change. The backups in step 5 are what protect your data.

The production database starts **empty**. It contains only the administrator account you create in step 3. No demo data is loaded.

---

## 1. Create the database (Neon)

1. Sign up at https://neon.tech (signing in with GitHub is easiest; no card needed).
2. Create a project (this one uses **AWS US East (N. Virginia)**, PostgreSQL 18). Put the Render service in the same region.
3. On the project dashboard, click **Connect** and copy **two** connection strings:
   - **Pooled** (Connection pooling **on**, the host contains `-pooler`). The app uses this one for normal traffic.
   - **Direct** (Connection pooling **off**). Migrations, backups and restores use this one, because they need a real session that the pooler (PgBouncer, transaction mode) doesn't provide.

   They contain the database password. Keep them private: don't commit them and don't paste them into chats.

   With the Neon CLI (`npm i -g neon`, then `neon login`), `neon env pull --file .env.neon` writes both into `.env.neon`, which git ignores. Don't pull into `.env`: that file holds the local development settings, and pulling into it would point local development at the live database.

## 2. Deploy the app (Render)

The code must be on GitHub first (`git push`).

1. Sign up at https://render.com with your GitHub account (no card needed for the free plan).
2. Click **New → Blueprint**. Give Render access to this repository and select it.
3. Render reads `render.yaml` and shows one service, **ucas**, in the Virginia region. It asks for:
   - **DATABASE_URL**: the pooled Neon string.
   - **DATABASE_URL_UNPOOLED**: the direct Neon string.

   `SECRET_KEY` is generated automatically. `APP_ENV=production` is already set.

   Creating the service by hand (**New → Web Service**) instead? Choose Language **Docker**, Region **Virginia (US East)**, Instance type **Free**, and leave Root Directory empty. Add the 4 variables above (`APP_ENV=production`, `SECRET_KEY` via **Generate**). Set Health Check Path to `/api/live`.
4. Click **Apply**. The first build takes about 5–10 minutes. Database tables are created automatically on start, over the direct connection.
5. When it shows **Live**, open `https://<your-service>.onrender.com/api/health`. You should see:
   ```json
   {"status":"ok","database":"ok"}
   ```

## 3. Create the administrator

**Easiest: in Render.** Add two environment variables, `ADMIN_USERNAME` and `ADMIN_PASSWORD` (at least 10 characters), and redeploy. On start the app creates that account if it doesn't exist yet; the log shows `admin bootstrap: created: administrator '...'`. It never changes an existing account. After your first successful login, **delete `ADMIN_PASSWORD` in Render**, so the password isn't kept in plain text there.

**Or from your PC:**

Run this in **PowerShell** (not Git Bash, which cannot hide the password prompt):

```powershell
cd backend
$env:DATABASE_URL = "<the direct Neon connection string>"
.venv\Scripts\python -m app.create_admin <your-admin-username>
Remove-Item Env:DATABASE_URL
```

Type the password when asked, twice. It must be at least 10 characters; use a long one (16 or more). It is stored only as a hash.

- **Forgot the password?** Run the same command again with the same username. It resets the password and clears any lockout.
- **Login protection:** 5 wrong passwords lock the account for 15 minutes.

## 4. Use it

Open `https://<your-service>.onrender.com` and sign in. Then add, in this order: faculties, classrooms, teachers, lectures. After that you can allocate classrooms.

The first visit after a quiet period takes about a minute while Render wakes the service.

## 5. Backups (important)

Neon's free plan is not a backup system. Make your own copies:

- every month,
- **before closing a semester**,
- before any large change.

You need Docker Desktop running. In PowerShell, from the project folder:

```powershell
.\scripts\backup.ps1 -DatabaseUrl "<the direct Neon connection string>"
```

This writes `backups\ucas-YYYY-MM-DD-HHMM.dump`. Copy it somewhere safe, such as a USB drive or OneDrive. The file contains all data, including the admin password hash.

To restore a backup (replaces all data in the target database):

```powershell
.\scripts\restore.ps1 -File backups\ucas-2026-12-03-1200.dump -DatabaseUrl "<connection string>"        # shows what it would do
.\scripts\restore.ps1 -File backups\ucas-2026-12-03-1200.dump -DatabaseUrl "<connection string>" -Yes   # does it
```

## 6. End of semester

Open **End of semester** in the menu.

1. Make a backup (step 5).
2. Enter the semester name, for example `Fall 2026`.
3. Choose what happens to the lectures:
   - **Keep lectures, free the rooms:** lectures stay, unassigned, ready to allocate again.
   - **Delete all lectures:** start the next semester with an empty list.
4. Type `CLOSE SEMESTER` and confirm.

Every classroom is freed in one step. Faculties, classrooms, teachers and the allocation history are always kept. After closing, you can deactivate rooms or teachers freely on their own pages.

## 7. Updating the app

Push to GitHub. Render rebuilds and redeploys automatically, and database migrations run on start. Make a backup before a big update.

## If something goes wrong

| Problem | What to check |
|---------|---------------|
| Build fails on Render | Open the deploy log in Render; the error is at the end. |
| `/api/health` shows an error | Check `DATABASE_URL` and `DATABASE_URL_UNPOOLED` in Render → Environment. Both must be full Neon strings including `?sslmode=require`. |
| The page takes a minute to load | Normal on the free plan after 15 minutes without use. |
| Neon password leaked | In Neon, reset the database password. Then update both URLs in Render (Render redeploys) and use the new direct string for backups. |
| Locked out | Wait 15 minutes, or reset the password (step 3). |

## Other ways to host

- **University server:** `docker compose --profile full up -d --build`. See [README.md](README.md).
- **Single machine:** the same Docker Compose setup.
