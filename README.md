# HostelEase – Smart Hostel Management System

HostelEase is a B.Tech minor project for managing hostel student, room, allocation, and fee records through a Django application. It includes staff login, a live summary dashboard, and a student movement scanner.

The application uses Django's built-in administration site alongside custom management pages. Guardian alerts are recorded for review; the project does not send messages automatically.

## Project Overview

The project provides authenticated staff pages for maintaining student, room, allocation, and fee records, plus Django admin. At the hostel gate, staff can enter a student ID or scan a student QR code to alternate between check-out and check-in.

## Problem Statement

Hostel administration involves related records such as student details, room assignments, fee payments, and student movements. Keeping these records in separate manual processes makes them harder to find and maintain. HostelEase centralizes these records in Django. Local development uses SQLite; a PostgreSQL database can be selected with `DATABASE_URL` for deployment.

## Project Objectives

- Provide staff authentication and a central administration interface.
- Manage student, room, allocation, fee, and movement records.
- Support a staff-only student check-in/check-out workflow.
- Record daily guardian-alert cases for students without a recorded check-out.
- Provide a simple branded home page and dashboard navigation.

## Features by Module

### Admin Authentication

- Uses Django's built-in username/password authentication.
- Provides custom `/login/` and `/logout/` routes.
- The homepage is public; the dashboard and application views require authentication.
- Django admin is available to staff users at `/admin/`.

Create a superuser during setup to access the admin site. There is no separate public registration workflow.

### Student Management

- The student list supports search by name, student ID, or phone.
- Staff can add, view, edit, and delete student records. Student details include a generated QR code for the student ID.

### Room Management and Allocation

- The `Room` model stores a room number, type, and total bed count.
- `RoomAllocation` records connect students to rooms, beds, allocation dates, and active/vacated status.
- The room page displays rooms with occupied and available bed counts. Staff can add, edit, and view rooms.
- Staff can allocate a student to an available bed, view current and past allocations, and vacate an active allocation. Rooms with allocation history cannot be deleted.

### Fee Management

- `FeePayment` stores payment amounts, due and payment dates, payment methods, transaction IDs, and status.
- `FeeReminder` stores reminder records associated with students and fee payments.
- The fee page supports searching and filtering payments by status. Staff can add, view, edit, and delete fee records.

No payment gateway or automatic fee-reminder delivery is configured.

### Dashboard and Statistics

- `/dashboard/` shows live totals for students, rooms, bed occupancy, fees, and student movements using the current database records.

### Student Movement Tracking

- `StudentMovement` records movement date, check-out/check-in times, inside/outside status, and guardian-alert status fields.
- A new scan records a check-out. Scanning the same student again while they have an open movement records a check-in.
- The scan endpoints are restricted to staff users.

### QR Scanning

- `/hostel/scan/` lets staff enter an ID manually or use the camera to decode a student QR code.
- The page submits the ID to `/hostel/scan-qr/`; the endpoint records the movement and returns a JSON result. Camera use requires HTTPS or localhost and the QR decoder library to load. Manual entry remains available.
- `test_qr.py` generates a sample QR image for `STU001`.

### Guardian Alerts

- `GuardianAlertLog` stores one alert record per student per day.
- The `check_guardian_alerts` management command creates a pending record for students with a guardian contact and no check-out recorded for the current date.
- Re-running the command does not create duplicate daily records.

The command only logs pending alerts in the database and console. It does **not** send SMS, email, or other notifications, and no scheduler is configured.

## Technology Stack

- **Language:** Python
- **Backend:** Django 6.1.3
- **Database:** SQLite locally; PostgreSQL when configured with `DATABASE_URL`
- **Frontend:** HTML, CSS, JavaScript, and Django templates
- **QR image generation:** `qrcode[pil]`

Dependencies are listed in [`requirements.txt`](requirements.txt).

## Project Architecture

- `config/` contains Django settings and the root URL configuration.
- `accounts/` contains authentication and dashboard views. `students/`, `rooms/`, and `fees/` contain their forms, views, URLs, and templates.
- `hostel/` contains shared domain models, admin registrations, movement-scanning views, migrations, and the guardian-alert management command.
- `templates/` contains shared and room pages; app-specific student and fee pages are under their apps' `templates/` directories.
- `static/` contains stylesheets and JavaScript. Local SQLite data is stored in `db.sqlite3`.

## Folder Structure

```text
smart_hostel-management-system/
├── accounts/
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── tests.py
│   └── views.py
├── config/
│   ├── asgi.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── fees/
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── urls.py
│   ├── views.py
│   └── tests.py
├── hostel/
│   ├── management/commands/
│   │   └── check_guardian_alerts.py
│   ├── migrations/
│   │   ├── 0001_initial.py
│   │   ├── 0002_studentmovement.py
│   │   ├── 0003_alter_studentmovement_options_and_more.py
│   │   └── 0004_guardianalertlog.py
│   ├── templates/hostel/
│   │   └── scan.html
│   ├── apps.py
│   ├── admin.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── rooms/
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── urls.py
│   ├── views.py
│   └── tests.py
├── students/
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── urls.py
│   ├── views.py
│   └── tests.py
├── static/
│   ├── css/style.css
│   └── js/main.js
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── home.html
│   ├── login.html
│   └── rooms.html
├── .gitignore
├── README.md
├── manage.py
├── requirements.txt
└── test_qr.py
```

## Installation Prerequisites

- Windows 10 or later.
- Python compatible with the pinned Django 6.1.3 release.
- PowerShell.
- Git, if cloning the project from a repository.

## Installation and Setup (Windows)

Open PowerShell in the cloned project folder. Run the setup commands from that folder.

### Create and Activate a Virtual Environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, allow scripts for the current PowerShell process only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Install Dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Configure Local Environment

The application requires a private Django signing key from the environment. Generate a fresh key for your local environment and configure development-only settings in PowerShell:

```powershell
$env:DJANGO_SECRET_KEY = (& python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
$env:DJANGO_DEBUG = "true"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,[::1]"
```

These values apply only to the current PowerShell session. Set a different private key, `DJANGO_DEBUG=false`, and deployment-specific `DJANGO_ALLOWED_HOSTS` in any deployed environment. Do not commit environment files or secrets. Django does not load `.env` files automatically.

### Apply Database Migrations

```powershell
python manage.py migrate
```

### Create an Administrator Account

```powershell
python manage.py createsuperuser
```

Follow the prompts to set the username, email address, and password.

### Run the Development Server

```powershell
python manage.py runserver
```

Open <http://127.0.0.1:8000/> in a browser. Stop the server with `Ctrl+C`.

## Important Application URLs

| URL | Purpose | Access |
| --- | --- | --- |
| `/` | Public home page | Public |
| `/login/` | Sign in | Public |
| `/logout/` | Sign out | Authenticated session; submitted by POST |
| `/dashboard/` | Dashboard landing page | Authenticated |
| `/admin/` | Django administration | Staff user |
| `/students/` | Student list and management | Authenticated user |
| `/rooms/` | Room and allocation management | Staff user |
| `/fees/` | Fee payment management | Authenticated user |
| `/hostel/scan/` | Student movement scan page | Staff user |
| `/hostel/scan-qr/` | POST endpoint accepting `student_id` and returning JSON | Staff user |

## Configuration and Environment Variables

The project reads `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, and `DJANGO_ALLOWED_HOSTS` from the process environment. `DJANGO_SECRET_KEY` is required; debug mode defaults to disabled. SQLite is used when `DATABASE_URL` is unset, and PostgreSQL is selected when it is set. Static files are served with WhiteNoise in production. Set the secret key and deployment host configuration in the deployment environment; Django does not load `.env` files automatically.

## Testing and Useful Commands

Run Django's system checks:

```powershell
python manage.py check
```

Run the automated tests:

```powershell
python manage.py test
```

The test suite covers authentication, dashboard summaries, student, room and fee workflows, and QR movement transitions.

Check whether model changes require new migrations:

```powershell
python manage.py makemigrations --check --dry-run
```

Create a QR image for the sample student ID:

```powershell
python test_qr.py
```

This writes `student_STU001.png` to the current directory. The script is a QR generator, not an automated test.

Create pending guardian-alert log records for the current date:

```powershell
python manage.py check_guardian_alerts
```

This command does not send notifications.
