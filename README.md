<div align="center">
  <img src="static/images/rahsepar-logo.svg" alt="Rahsepar Logo" width="220" />
  <h1>Rahsepar — Online Car Rental Management System</h1>
  <p><strong>طراحی و پیاده‌سازی سامانه تحت وب اجاره خودرو (رهسپار)</strong></p>
  <p>
    <a href="README.fa.md">نسخه فارسی (Persian README)</a> ·
    <a href="docs/FINAL_PROJECT_REPORT.md">گزارش نهایی پروژه (Markdown)</a> ·
    <a href="docs/FINAL_PROJECT_REPORT.pdf">گزارش نهایی (PDF)</a> ·
    <a href="docs/PROCESS_DIAGRAMS.md">نمودارهای فرآیند</a> ·
    <a href="docs/ASSET_CREDITS.md">منابع و مجوزها</a>
  </p>
</div>

---

## Overview

**Rahsepar (رهسپار)** is a Persian RTL modular Django + PostgreSQL web application built for an academic Web Programming course at **Azarbaijan Shahid Madani University (Faculty of Information Technology and Computer Engineering, Computer Engineering)**.

It implements the complete vehicle rental reservation workflow—from public fleet search, interactive Jalali calendar selection, and open-street pickup maps to server-side quotation integrity, transactional PostgreSQL exclusion guarantees, independent manager review, cancellation, and actual vehicle return handling—using Django server-rendered templates and Bootstrap 5.3 RTL without unnecessary microservice or SPA overhead.

---

## Visual Preview

| Homepage & Quick Search (Jalali RTL) | Fleet Listing & Filters (20 Demo Vehicles) |
| :---: | :---: |
| ![Rahsepar Homepage](docs/screenshots/home-desktop.png) | ![Rahsepar Fleet](docs/screenshots/fleet-desktop.png) |

| Vehicle Details & Pickup Map | Manager Dashboard & Analytics |
| :---: | :---: |
| ![Rahsepar Vehicle Detail](docs/screenshots/car-detail-desktop.png) | ![Rahsepar Manager Dashboard](docs/screenshots/manager-dashboard.png) |

---

## Core Capabilities

### Customer Capabilities
- Self-registration (strictly `CUSTOMER` role), login with rate limiting (`429` after repeated failures), and profile management.
- Optional email verification and simulated SMS OTP verification.
- Public fleet catalog with brand, keyword/city, daily price range slider, passenger capacity, and live Jalali availability filtering (`[start, end)` half-open intervals).
- Vehicle detail view featuring verified photos, specifications, Persian Toman pricing, pickup address & interactive Leaflet map, live AJAX quote calculation, and explicit server-bound quote confirmation when a daily price changes.
- Personal reservation dashboard ("My Rentals") showing full manager explanations, pending quota tracking (max 3 active pending requests), and pre-start cancellation (`start_date > today`).

### Administrator / Manager Capabilities
- Role-based access control (`Managers` / `Customers` permission groups) with safe superuser creation (`createsuperuser`).
- Full fleet CRUD with optimistic concurrency control (`Car.version` / `record_version`) across both Django Admin change forms and custom manager views, preventing silent lost updates between concurrent managers (with unsafe inline `daily_price` editing removed from the Admin changelist while keeping `daily_price` visible), plus intentional status controls (`AVAILABLE`, `RENTED`, `MAINTENANCE`).
- Independent contract review workflow (managers cannot approve their own requests — `403 Forbidden`), overdue unreturned blocking guards, and PostgreSQL `ExclusionConstraint` preventing overlapping `APPROVED` reservations.
- Physical vehicle return recording transitioning returned cars cleanly to `AVAILABLE` or `MAINTENANCE` while preserving valid future reservations.

### Graded Optional Features Included
- **Price range filtering** (validated slider + `min_price`/`max_price` form and AJAX support).
- **Email & simulated SMS reservation notifications** (`core/notifications.py`).
- **Pickup locations displayed on interactive Leaflet maps** across 5 Iranian cities (Tabriz, Tehran, Mashhad, Isfahan, Shiraz).

---

## Technology Stack & Architecture

- **Backend:** Python 3.14 · Django 5.1.15 · `jdatetime` / `jalali-core` · `python-decouple` · `Pillow`
- **Database:** PostgreSQL 18 (`btree_gist` `ExclusionConstraint` + row-level `select_for_update(of=('self',))` locks)
- **Frontend:** Django Templates · Bootstrap 5.3.3 RTL · Bootstrap Icons 1.11.3 · Vazirmatn 33.003 · Leaflet 1.9.4 · Chart.js 4.4.1 (all self-hosted locally in `static/vendor/` with zero runtime CDN dependency)

### Django Applications

| App | Responsibility |
|---|---|
| `accounts` | `CustomUser`, role groups, login throttling, HMAC email/OTP verification tokens, customer & manager dashboards |
| `fleet` | `CarBrand`, `Car` (with `version`, `demo_image`, `demo_seed_key`), authoritative `ready_today` (`[today, tomorrow)`) and date-range availability querysets, search/filtering, pickup coordinates |
| `rentals` | `RentalContract`, `RentalQuote`, PostgreSQL overlap `ExclusionConstraint`, atomic booking/review/cancel/return services, per-tab session-bound quotation flows (`?qflow=`) |
| `core` | Jalali date & Persian digit/Toman utilities (`core/jalali.py`), localized template filters, audit-safe `NotificationLog`, sensitive-log redaction middleware, `demo_seed_key`-isolated seeding & precheck commands |

---

## Project Structure

```text
django-car-rental-project/
├── accounts/                  # Users, authentication, RBAC & role dashboards
├── core/                      # Jalali utilities, notifications, logging, management commands
├── fleet/                     # Vehicle brands, inventory, search filters & pickup maps
├── rentals/                   # Transactional rental contracts, quotes & manager review
├── car_rental_config/         # Django settings (dev & HTTPS settings_test) & URL routing
├── static/
│   ├── css/                   # Rahsepar theme & RTL Jalali datepicker styles
│   ├── js/                    # Offline-ready RTL Jalali calendar widget
│   ├── images/                # Rahsepar SVG brand marks & favicon
│   ├── demo_cars/             # 20 optimized CC-licensed demo vehicle WebP photos
│   └── vendor/                # Local Bootstrap, Icons, Vazirmatn, Leaflet, Chart.js
├── templates/                 # Base layout, partials & app templates
├── backups/                   # Sanitized PostgreSQL SQL & Django JSON backups
├── docs/                      # Academic report (MD/PDF), diagrams, screenshots & credits
├── scripts/                   # Offline Mermaid SVG/PNG & Edge PDF export utilities
├── .env.example               # Safe environment configuration template
├── manage.py
├── requirements.txt
├── README.md
└── README.fa.md
```

---

## Installation & Setup (Windows PowerShell)

### 1. Clone and Create Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
Edit `.env` and set a strong random `SECRET_KEY`, `DEBUG=True` (for local demonstration), and your PostgreSQL credentials (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`).

### 3. Prepare PostgreSQL Database & Migrate
Create an empty PostgreSQL database matching `DB_NAME` in `.env` (for example `car_rental_db`), then apply migrations:
```powershell
python manage.py migrate
```

### 4. Seed Demonstration Data (20 Vehicles Across 5 Cities) or Create Admin
```powershell
# Optional: set initial demo passwords before seeding (recommended)
$env:SEED_ADMIN_PASSWORD = "ChooseStrongAdminPass!"
$env:SEED_CUSTOMER_PASSWORD = "ChooseStrongCustomerPass!"
python manage.py seed_data
Remove-Item Env:SEED_ADMIN_PASSWORD, Env:SEED_CUSTOMER_PASSWORD
```
> **Safe Seeding & Refreshing Demo Dates:** `seed_data` runs atomically under a PostgreSQL transaction advisory lock and identifies managed demonstration records strictly via `demo_seed_key` (with synthetic `@example.com` manager emails), so unrelated manual or historical records are never hijacked or overwritten. On an isolated demo database whose contract dates have aged, pass `python manage.py seed_data --force --refresh-demo-dates` to refresh only managed demo contract windows while preserving real customer contracts.

To create an administrator manually at any time:
```powershell
python manage.py createsuperuser
```

### 5. Start the Application
```powershell
python manage.py runserver
```
Open `http://127.0.0.1:8000/` in your browser.

---

## Localization, Dates & Maps

- **Persian UI & Digits:** All customer-facing prices (`۹٬۵۰۰٬۰۰۰ تومان`), durations, passenger capacities, and page counters render with Persian digits (`۰–۹`) and proper separators while preserving ASCII technical IDs, URLs, and server-side `Decimal` calculations.
- **Jalali Booking Dates, Gregorian DB Storage:** Rental search, booking inputs, dashboards, and email/SMS logs accept and display Jalali dates converted deterministically (`Asia/Tehran`) at the input/presentation boundary using `jdatetime` and a zero-CDN local JS calendar (`static/js/jalali-datepicker.js`). PostgreSQL continues storing standard Gregorian `date` columns.
- **Gregorian Manufacturing Years:** Vehicle model years remain Gregorian and are displayed with Persian numerals (e.g., `۲۰۲۳`).
- **Homepage Availability & Quoting Integrity:** The homepage "Ready for Immediate Rental Today" section (`خودروهای آماده تحویل امروز`) and available-vehicle counters reflect live effective availability across `[today, tomorrow)`, excluding vehicles held by active un-expired `PENDING` requests as well as active rentals. Same-vehicle quotation and price-confirmation flows across multiple browser tabs are isolated via server-stored `RentalQuote` rows keyed by an opaque `qflow` identifier bound to `(session_key, user, car)`.
- **Pickup Maps & Offline Behavior:** Demonstration pickup points are illustrative public meeting areas across Tabriz, Tehran, Mashhad, Isfahan, and Shiraz (4 vehicles per city), and vehicle photographs are clearly labeled as illustrative samples. If OpenStreetMap tiles are unreachable offline, vehicle photos, Persian UI, Jalali calendar, price calculations, text addresses, and GPS coordinates remain fully functional.

---

## Email & SMS Behavior

- **Email:** When `EMAIL_HOST` is omitted in `.env`, Rahsepar uses Django's local console backend (`status='SIMULATED'`, `is_sent=False`) so local demonstrations work reliably offline. When `EMAIL_HOST` (or explicit `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`) and valid SMTP credentials are configured, real SMTP delivery is attempted cleanly (`SENT` on success, `FAILED` on transport error—never falsely marked as sent or simulated).
- **SMS:** SMS notifications (reservation updates and optional OTP verification) operate strictly in **simulated mode** (`status='SIMULATED'`, `is_sent=False`); no paid SMS gateway is connected.

---

## Database Backup & Clean Restoration

Sanitized demonstration backups (`unusable` passwords, zero active sessions/tokens/admin logs) are included in `backups/`:
- `backups/phase4_final_postgres.sql` (UTF-8 PostgreSQL dump)
- `backups/phase4_final_db_backup.json` (UTF-8 Django fixture)

### Option A: Restore from JSON Fixture
```powershell
# On a fresh empty PostgreSQL database configured in .env:
python manage.py migrate
python manage.py loaddata backups/phase4_final_db_backup.json
python manage.py createsuperuser
```

### Option B: Restore from PostgreSQL SQL Dump
```powershell
psql -v ON_ERROR_STOP=1 -h 127.0.0.1 -U postgres -d your_empty_db -f backups/phase4_final_postgres.sql
python manage.py migrate --check
python manage.py createsuperuser
```
For existing seeded user accounts restored from sanitized backups (whose password fields are unusable by design), assign a local password with `python manage.py changepassword <username>` or run `seed_data` on a fresh DB with `SEED_ADMIN_PASSWORD` / `SEED_CUSTOMER_PASSWORD`.

---

## Automated Testing

Run verification checks sequentially against PostgreSQL:
```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py test --settings=car_rental_config.settings_test
```
> All **150** automated tests (including multi-connection PostgreSQL concurrency tests using `TransactionTestCase`, same-vehicle multi-tab quote isolation, optimistic vehicle editing without Admin changelist lost updates, `demo_seed_key`-isolated seeding and V2/V3 upgrades, homepage `[today, tomorrow)` pending-hold consistency, historical migration checks, Jalali boundary tests across 2024–2035, and notification simulation/SMTP failure checks) are self-contained and pass cleanly across both development and HTTPS (`settings_test`) configurations whether `SEED_ADMIN_PASSWORD` / `SEED_CUSTOMER_PASSWORD` are set or unset.
>
> **Environment Note (Python 3.14):** Tested on Python `3.14.8` with Django `5.1.15` and PostgreSQL `18`. Because Django 5.1 does not natively support Python 3.14 `super().__copy__()` in `BaseContext`, `car_rental_config/__init__.py` applies a minimal targeted runtime patch (`_patch_django_basecontext_copy_for_py314`) while preserving Django 5.1.x stability without speculative major framework upgrades.

---

## Documentation & Asset Attribution

- Academic Persian Report: [docs/FINAL_PROJECT_REPORT.md](docs/FINAL_PROJECT_REPORT.md) · [PDF](docs/FINAL_PROJECT_REPORT.pdf)
- Business Process Diagrams: [docs/PROCESS_DIAGRAMS.md](docs/PROCESS_DIAGRAMS.md) · [Interactive Viewer](docs/diagrams/present_diagrams.html)
- Third-Party Photo & Library Licenses: [docs/ASSET_CREDITS.md](docs/ASSET_CREDITS.md) · [Vendor Licenses](static/vendor/LICENSES.md)

---

## Authors

- **Soroush Hamedi** (`سروش حامدی`)
- **Noora Norasfard** (`نورا نورس فرد`)

**Course:** Web Programming (`برنامه‌نویسی وب`) · Computer Engineering · Faculty of Information Technology & Computer Engineering · **Azarbaijan Shahid Madani University** · Fall/Winter Semester 1405–1406 (`نیمسال اول ۱۴۰۵–۱۴۰۶`)
