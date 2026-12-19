# DocForge setup

## Requirements

- PHP **7.4+** (targeting PHP 7 server compatibility — no PHP 8-only syntax)
- MariaDB / MySQL
- Composer
- Optional: `pdftotext` (poppler-utils) for better PDF text extraction

## Install

```bash
cd web/docforge/app
composer install
```

Create the database and import schema:

```bash
mysql -u root -p -e "CREATE DATABASE docforge CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -u root -p docforge < config/schema.sql
# or, using config.local.php settings (CLI only):
php app/bin/install-schema.php
```

There is no web installer. Never upload a setup script to the web root.

Set environment variables (or edit `app/config/config.php`):

- `DOCFORGE_DB_HOST`
- `DOCFORGE_DB_PORT`
- `DOCFORGE_DB_NAME`
- `DOCFORGE_DB_USER`
- `DOCFORGE_DB_PASS`

## Sign-in (required)

Every page and API endpoint requires sign-in (deny by default). Add an account
to `app/config/config.local.php` (never commit it):

```php
'auth' => array('users' => array('yourname' => '<hash>')),
```

Create the hash with `php app/bin/make-password-hash.php`. With no account
configured the site shows the sign-in page and nothing else.

## Web root

Point your vhost document root at:

```
web/docforge/home
```

`app/` and `storage/` are denied by `.htaccess`.

## Cron

Hourly upload sweeper (FR-9):

```
0 * * * * php /path/to/web/docforge/app/bin/sweep-uploads.php
```

## Phase 1 scope

- Upload → fingerprint → job queue → PDF/DOCX/MD/TXT parsing
- PHP-native analysis (TextRank, RAKE, pattern references, statistics)
- Markdown + JSON export → library

Sidecar services (GROBID, spaCy, camelot, OCR) are Phase 2.

## Data owner and classification (F-15)

- Data Owner for the DocForge library, uploads and logs: TODO(Brian)
- Classification: **Confidential** until the Data Owner classifies it (UCC Data
  Classification Procedure: unclassified data is treated as Confidential).
  Reports hold the full text of uploaded documents, which may include HR and
  personal data.

## Backup and restore (F-16)

- What the host backs up (database and `storage/reports/`), how often, and how
  long backups are kept: TODO(Brian)
- Backups must follow the same retention as the live data (see `retention` in
  `app/config/config.php`).
- Restore test: TODO(Brian), record the date and result of one test restore.

## EU AI Act (F-19)

Components: tesseract.js LSTM OCR (in the browser, Redact page), statistical
language detection (n-gram), TextRank/RAKE extractive ranking. No generative
model, no profiling, no decisions about people. BERT NER is planned, not built.

- EU AI Act Compliance Checker result and risk category: TODO(Brian), run the
  checker and record the outcome here. Repeat before adding BERT NER.
