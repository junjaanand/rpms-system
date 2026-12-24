# Recruitment & Placement Management System (RPMS)

Django + MySQL + Pure HTML/CSS/JS web application (plus the original Python console CLI) built on the `recruitment_portal` MySQL database.

## Setup (Windows PowerShell)

1. Create a virtual environment and install dependencies:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

2. Configure environment variables (copy `.env.example` to `.env` and set a strong `DJANGO_SECRET_KEY`):

```powershell
Copy-Item .env.example .env
```

   For local development set `DJANGO_DEBUG=True` and a generated `DJANGO_SECRET_KEY` in `.env` (or export `DJANGO_SECRET_KEY` and `DJANGO_DEBUG` in your shell).

3. Initialize the MySQL schema **before** running Django migrations.
   All 17 RPMS domain models in `portal/models.py` use `managed = False` mapped to `sql/rpms_schema.sql`, so `manage.py migrate` only creates Django's built-in `auth_*`, `admin_*`, `contenttypes`, and `sessions` tables — it does **not** create the RPMS tables.

   Ensure MySQL 8.x is running on `localhost:3306` and set your local MySQL credentials (`<your-user>` / `<your-password>` / `recruitment_portal`) in `rpms/util/db_connection.py`.

   > **Warning:** `sql/rpms_schema.sql` (and `sql/rpms_full_setup.sql`) begins with `DROP DATABASE IF EXISTS recruitment_portal;` and recreates the database from scratch. **Running it again deletes all existing data** in `recruitment_portal`, so skip this step if your database is already set up with data you want to keep.

   **Option A — Schema + Sample Data (recommended for local demo):**
   Run `sql/rpms_schema.sql` first, then `sql/rpms_sample_data.sql` (or run `sql/rpms_full_setup.sql`, which combines both):

```powershell
Get-Content -Raw sql\rpms_schema.sql | & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u <your-user> -p --default-character-set=utf8mb4
Get-Content -Raw sql\rpms_sample_data.sql | & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u <your-user> -p --default-character-set=utf8mb4
```

   **Option B — Clean Schema Only (no sample rows):**

```powershell
Get-Content -Raw sql\rpms_schema.sql | & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u <your-user> -p --default-character-set=utf8mb4
```

   *(Note: If you alter any table or column in `sql/rpms_schema.sql`, update the corresponding `managed = False` model in `portal/models.py` to keep them in sync.)*

4. Run Django auth/session migrations and seed demo staff accounts + active sample job deadlines:

```powershell
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo_refresh
```

## Run the Web Application

```powershell
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open **http://127.0.0.1:8000/** in your browser.

Demo accounts (also available via one-click fill buttons on `/login/`):
- **Admin**: `admin` / `admin123`
- **Recruiter**: `amit.recruiter` / `recruiter123`
- **Placement Officer**: `neha.placement` / `placement123`

## Run Automated Tests

The test runner creates an isolated `test_recruitment_portal` database, executes `sql/rpms_schema.sql`, and runs Django's test suite without modifying your live `recruitment_portal` data:

```powershell
.venv\Scripts\python.exe manage.py test portal -v 2
```

## Run the Original Console CLI

```powershell
.venv\Scripts\python.exe main.py
```
