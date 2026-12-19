<?php
/**
 * DocForge configuration — adjust for your environment.
 * Production overrides: config.local.php (not in git).
 */

$config = array(
    'db' => array(
        'host' => getenv('DOCFORGE_DB_HOST') ?: '127.0.0.1',
        'port' => getenv('DOCFORGE_DB_PORT') ?: '3306',
        'name' => getenv('DOCFORGE_DB_NAME') ?: 'docforge',
        'user' => getenv('DOCFORGE_DB_USER') ?: 'docforge',
        'pass' => getenv('DOCFORGE_DB_PASS') ?: '',
        'charset' => 'utf8mb4',
    ),
    'storage' => array(
        'uploads_tmp' => dirname(__DIR__, 2) . '/storage/uploads-tmp',
        'reports' => dirname(__DIR__, 2) . '/storage/reports',
        'logs' => dirname(__DIR__, 2) . '/storage/logs',
    ),
    'limits' => array(
        'max_upload_bytes' => 500 * 1024 * 1024, // FR-2 / OQ-2
        'library_per_page' => 20,
        'upload_sweep_seconds' => 3600, // FR-9 sweeper
    ),
    // Interim scanned-PDF OCR (Phase 3 preview) — requires pdftoppm + tesseract on the server.
    'pdf_ocr' => array(
        'enabled' => true,
        'max_pages' => 25,
        'dpi' => 150,
        'lang' => 'eng',
    ),
    'app' => array(
        'base_path' => '/web/docforge/home',
        'knowledge_layer_version' => '1.0',
        // Shared-hosting fallback: exec() is disabled, so jobs are processed
        // via an HTTP self-dispatch to api/process.php. This token guards it.
        // No default: set it in config.local.php or the environment. When it
        // is missing the web worker refuses to run (fail closed, F-05).
        'worker_token' => getenv('DOCFORGE_WORKER_TOKEN') ?: '',
        // Absolute URL of the home/ directory used for worker dispatch, e.g.
        // https://example.org/web/docforge/home  (empty = derive from SERVER_NAME).
        'base_url' => getenv('DOCFORGE_BASE_URL') ?: '',
        // F-12: redirect HTTP to HTTPS and send HSTS. Turn on only once the
        // site has a certificate that matches its hostname (Needs Brian).
        'force_https' => false,
        'canonical_host' => '',
    ),
    // F-02 interim sign-in. Accounts go in config.local.php only:
    //   'auth' => array('users' => array('name' => '<password_hash output>'))
    // With no accounts configured the site stays closed (deny by default).
    'auth' => array(
        'users' => array(),
        'idle_seconds' => 7200,
    ),
    // F-07 retention. TODO(Brian): set each period from the UCC Records
    // Retention Schedule once decided. null = keep (nothing is purged).
    // Left off on purpose while the audit's possible incident is open, so no
    // evidence is removed. Run app/bin/purge.php from cron, or set
    // purge_on_request to true where cron is not available (runs at most hourly).
    'retention' => array(
        'reports_days' => null,     // TODO(Brian)
        'jobs_days' => null,        // TODO(Brian)
        'logs_days' => null,        // TODO(Brian)
        'log_max_bytes' => 5 * 1024 * 1024, // rotate docforge.log above this size
        'sweep_uploads' => true,    // temp uploads older than upload_sweep_seconds
        'purge_on_request' => false,
    ),
    'tables' => array(
        'jobs' => 'df_jobs',
        'job_uploads' => 'df_job_uploads',
        'reports' => 'df_reports',
        'report_keyphrases' => 'df_report_keyphrases',
        'report_entities' => 'df_report_entities',
        'report_references' => 'df_report_references',
    ),
);

$local = __DIR__ . '/config.local.php';
if (is_file($local)) {
    $override = require $local;
    if (is_array($override)) {
        $config = array_replace_recursive($config, $override);
    }
}

return $config;
