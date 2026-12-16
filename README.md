# Recruitment & Placement Management System (RPMS)

Django + MySQL + Pure HTML/CSS/JS web application (plus the original Python console CLI) built on the `recruitment_portal` MySQL database.

## Setup (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

1. Ensure MySQL 8.x is running on `localhost:3306` and verify credentials in `rpms/util/db_connection.py` (`root` / `root` / `recruitment_portal`).
2. Initialize schema and sample data if not already loaded:
   - Execute `sql/rpms_full_setup.sql` in MySQL.
3. Run Django migrations and seed demo staff accounts + active job deadlines:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo_refresh
```

## Run the Web Application

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open **http://127.0.0.1:8000/** in your browser.

Demo accounts (also available via one-click fill buttons on `/login/`):
- **Admin**: `admin` / `admin123`
- **Recruiter**: `amit.recruiter` / `recruiter123`
- **Placement Officer**: `neha.placement` / `placement123`

## Run Automated Tests

```powershell
.\.venv\Scripts\python.exe manage.py test portal -v 2
```

## Run the Original Console CLI

```powershell
.\.venv\Scripts\python.exe main.py
```
