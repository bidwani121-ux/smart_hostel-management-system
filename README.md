# HostelEase – Smart Hostel Management System

HostelEase is a college project that brings core hostel records and staff workflows together in a Django application. It uses Django's built-in administration site for managing records, with a custom home page, login page, dashboard shell, and a staff-only student movement scanner.

> **Implementation note:** This README describes the current code, not a feature plan. Some areas are represented by Django models and admin records rather than complete custom management screens. Dashboard statistics, automated guardian messaging, and camera-based QR decoding are not currently implemented.

## Project Overview

The project provides a starting point for maintaining student, room, allocation, fee, and hostel movement records. Authenticated staff can access the Django admin interface. The hostel gate workflow accepts a student's ID on the QR scan page and alternates between recording a check-out and check-in.

## Problem Statement

Hostel administration involves related records such as student details, room assignments, fee payments, and student movements. Keeping these records in separate manual processes makes them harder to find and maintain. HostelEase centralizes the implemented records in a Django application backed by SQLite.

## Project Objectives

- Provide staff authentication and a central administration interface.
- Store student, room, allocation, fee, attendance, complaint, and movement records.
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

- The `Student` model stores a student ID, name, gender, phone, email, guardian contact, and admission date.
- Student records are managed through Django admin.
- The `/students/` link redirects to the admin student list.

### Room Management and Allocation

- The `Room` model stores a room number, type, and total bed count.
- `RoomAllocation` records connect students to rooms, beds, allocation dates, and active/vacated status.
- The room admin list displays occupied and available bed counts based on active allocations.
- `/rooms/` redirects to the admin room list.

The repository includes a room-directory template, but it is not currently connected to a data-backed room view.

### Fee Management

- `FeePayment` stores payment amounts, due and payment dates, payment methods, transaction IDs, and status.
- `FeeReminder` stores reminder records associated with students and fee payments.
- Both record types are managed through Django admin.
- `/fees/` redirects to the admin fee-payment list.

No payment gateway or automatic fee-reminder delivery is configured.

### Dashboard and Statistics

- `/dashboard/` provides a login-protected landing page with navigation to the admin and management areas.
- The page does not currently calculate or display live hostel statistics.

### Student Movement Tracking

- `StudentMovement` records movement date, check-out/check-in times, inside/outside status, and guardian-alert status fields.
- A new scan records a check-out. Scanning the same student again while they have an open movement records a check-in.
- The scan endpoints are restricted to staff users.

### QR Scanning

- `/hostel/scan/` displays a page where staff can enter or scan a student ID.
- The page submits the ID to `/hostel/scan-qr/`; the endpoint returns a JSON result and records the movement.
- `test_qr.py` is a small standalone script that generates a QR image for the sample ID `STU001`.

The page does not access a camera or decode QR images itself; it submits the student ID as text.

### Guardian Alerts

- `GuardianAlertLog` stores one alert record per student per day.
- The `check_guardian_alerts` management command creates a pending record for students with a guardian contact and no check-out recorded for the current date.
- Re-running the command does not create duplicate daily records.

The command only logs pending alerts in the database and console. It does **not** send SMS, email, or other notifications, and no scheduler is configured.

## Technology Stack

- **Language:** Python
- **Backend:** Django 6.1.3
- **Database:** SQLite
- **Frontend:** HTML, CSS, JavaScript, and Django templates
- **QR image generation:** `qrcode[pil]`

Dependencies are listed in [`requirements.txt`](requirements.txt).

## Project Architecture

- `config/` contains Django settings and the root URL configuration.
- `accounts/`, `students/`, `rooms/`, and `fees/` are registered Django apps. The latter three currently have placeholder models and views; the active hostel domain models are in `hostel/`.
- `hostel/` contains the domain models, admin registrations, movement-scanning views, migrations, tests, and guardian-alert management command.
- `templates/` contains the shared layout and the home, login, dashboard, and room templates.
- `static/` contains the shared stylesheet and JavaScript for the interface.
- SQLite stores local application data in `db.sqlite3`.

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

There are no `forms.py` modules in the current repository.

## Installation Prerequisites

- Windows 10 or later.
- Python compatible with the pinned Django 6.1.3 release.
- PowerShell.
- Git, if cloning the project from a repository.

## Installation and Setup (Windows)

Open PowerShell and change to the project folder:

```powershell
cd "C:\internship project\smart_hostel-management-system"
```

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
| `/students/` | Redirects to student records in Django admin | Staff access required for admin records |
| `/rooms/` | Redirects to room records in Django admin | Staff access required for admin records |
| `/fees/` | Redirects to fee-payment records in Django admin | Staff access required for admin records |
| `/hostel/scan/` | Student movement scan page | Staff user |
| `/hostel/scan-qr/` | POST endpoint accepting `student_id` and returning JSON | Staff user |

## Configuration and Environment Variables

The project currently does not load a `.env` file or read custom environment variables. SQLite is configured in `config/settings.py`, and the default database file is `db.sqlite3`.

The current settings are intended for local development (`DEBUG = True`, local allowed hosts, and a development secret key). Before deploying anywhere beyond a local development machine, configure a private secret key, disable debug mode, set appropriate allowed hosts, and review Django's deployment security checklist.

## Testing and Useful Commands

Run Django's system checks:

```powershell
python manage.py check
```

Run the automated tests:

```powershell
python manage.py test
```

The current tests cover the login/dashboard/logout flow, QR movement transitions, and duplicate prevention for guardian-alert logs.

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
