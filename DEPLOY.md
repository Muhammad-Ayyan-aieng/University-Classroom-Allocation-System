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
2. Create a project:
   - Name: `ucas`
   - Region: **AWS Europe Central (Frankfurt)**, which is close to the Render region used below.
   - Keep the default PostgreSQL version.
3. On the project dashboard, click **Connect**. Turn **Connection pooling off** and copy the connection string. It looks like:
   ```
   postgresql://neondb_owner:XXXXXXXX@ep-something-123456.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require
   ```
   This string contains the database password. Keep it private: don't commit it and don't paste it into chats.

## 2. Deploy the app (Render)

The code must be on GitHub first (`git push`).

1. Sign up at https://render.com with your GitHub account (no card needed for the free plan).
2. Click **New → Blueprint**. Give Render access to this repository and select it.
3. Render reads `render.yaml` and shows one service, **ucas**. It asks for **DATABASE_URL**: paste the Neon string from step 1.
   - `SECRET_KEY` is generated automatically. `APP_ENV=production` is already set.
4. Click **Apply**. The first build takes about 5–10 minutes. Database tables are created automatically on start.
5. When it shows **Live**, open `https://<your-service>.onrender.com/api/health`. You should see:
   ```json
   {"status":"ok","database":"ok"}
   ```

## 3. Create the administrator (from your PC)

Run this in **PowerShell** (not Git Bash, which cannot hide the password prompt):

```powershell
cd backend
$env:DATABASE_URL = "<the Neon connection string>"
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
.\scripts\backup.ps1 -DatabaseUrl "<the Neon connection string>"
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
| `/api/health` shows an error | Check `DATABASE_URL` in Render → Environment. It must be the full Neon string including `?sslmode=require`. |
| The page takes a minute to load | Normal on the free plan after 15 minutes without use. |
| Neon password leaked | In Neon, reset the database password. Then update `DATABASE_URL` in Render (Render redeploys) and use the new string for backups. |
| Locked out | Wait 15 minutes, or reset the password (step 3). |

## Other ways to host

- **University server:** `docker compose --profile full up -d --build`. See [README.md](README.md).
- **Single machine:** the same Docker Compose setup.
