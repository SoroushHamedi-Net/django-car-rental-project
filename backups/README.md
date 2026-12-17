# Database Backups — Rahsepar (پشتیبان‌های پایگاه‌داده رهسپار)

This directory contains sanitized PostgreSQL SQL dumps (UTF-8, free of role-ownership `OWNER TO` statements and privilege grants) and Django JSON fixtures across the academic project phases. `phase2_postgres.sql`, `phase3_postgres.sql`, and `phase4_final_postgres.sql` were exported with `pg_dump --encoding=UTF8 --no-owner --no-privileges --clean --if-exists`; `phase1_postgres.sql` is a sanitized UTF-8 initial schema and metadata dump with ownership statements removed (without `--clean` `DROP` statements, intended for a fresh empty database).

All backups in this repository have been sanitized for safe public distribution:
- **Zero usable password hashes** (all account password fields use Django unusable password markers `!`).
- **Zero active sessions** (`django_session`), **zero verification tokens/OTPs** (`accounts_verificationtoken`), **zero admin audit logs** (`django_admin_log`), and **zero transient rental quotes** (`rentals_rentalquote`).
- **Synthetic demonstration identities only** (no personal emails, real phone numbers, or production credentials).

## Files

| Phase | Files | Schema / Scope |
|---|---|---|
| **Phase 1** | `phase1_postgres.sql`, `phase1_db_backup.json` | Initial schema, permissions, and content types (`0` user accounts). |
| **Phase 2** | `phase2_postgres.sql`, `phase2_db_backup.json` | Phase 2 schema and initial demonstration catalog (`5` brands, `11` cars, `13` contracts, `7` sanitized accounts). |
| **Phase 3** | `phase3_postgres.sql`, `phase3_db_backup.json` | Phase 3 schema with custom managers/session features (`5` brands, `11` cars, `13` contracts, `7` sanitized accounts). |
| **Phase 4 (Final Release)** | `phase4_final_postgres.sql`, `phase4_final_db_backup.json` | **Final V4 release database**: `2` role groups (`Customers`, `Managers`), `6` demonstration accounts, `11` brands, `20` vehicles across 5 Iranian cities, `11` rental contracts, and `2` notification logs. |

## Restoring the Final Release Backup

### Option A — JSON Fixture (`loaddata`)
On a fresh empty PostgreSQL database configured in `.env`:
```powershell
python manage.py migrate
python manage.py loaddata backups/phase4_final_db_backup.json
python manage.py createsuperuser
```

### Option B — PostgreSQL SQL Dump (`psql`)
```powershell
psql -v ON_ERROR_STOP=1 -h 127.0.0.1 -U <pg_user> -d your_empty_db -f backups/phase4_final_postgres.sql
python manage.py migrate --check
python manage.py createsuperuser
```

To assign a local password to any restored demonstration account (`manager1`, `manager2`, `customer1`–`customer4`), run:
```powershell
python manage.py changepassword <username>
```
