<?php
/**
 * Application bootstrap — loads autoloader, config, session.
 */

if (!function_exists('df_is_https')) {
    /** @param array<string,mixed> $server */
    function df_is_https(array $server)
    {
        return (!empty($server['HTTPS']) && $server['HTTPS'] !== 'off')
            || (isset($server['SERVER_PORT']) && (int) $server['SERVER_PORT'] === 443)
            || (isset($server['HTTP_X_FORWARDED_PROTO']) && strtolower($server['HTTP_X_FORWARDED_PROTO']) === 'https');
    }

    /**
     * F-12: where to redirect a plain-HTTP request when app.force_https is on.
     * @param array<string,mixed> $config
     * @param array<string,mixed> $server
     * @return string|null
     */
    function df_https_redirect(array $config, array $server)
    {
        if (empty($config['app']['force_https']) || df_is_https($server)) {
            return null;
        }
        $host = isset($config['app']['canonical_host']) && $config['app']['canonical_host'] !== ''
            ? $config['app']['canonical_host']
            : (isset($server['SERVER_NAME']) ? $server['SERVER_NAME'] : '');
        if ($host === '') {
            return null;
        }
        $uri = isset($server['REQUEST_URI']) ? $server['REQUEST_URI'] : '/';
        return 'https://' . $host . $uri;
    }
}

$dfEarlyConfig = require dirname(__DIR__) . '/config/config.php';
if (PHP_SAPI !== 'cli') {
    $dfRedirect = df_https_redirect($dfEarlyConfig, $_SERVER);
    if ($dfRedirect !== null) {
        header('Location: ' . $dfRedirect, true, 301);
        exit;
    }
    if (!empty($dfEarlyConfig['app']['force_https']) && df_is_https($_SERVER)) {
        header('Strict-Transport-Security: max-age=31536000');
    }
    // Good practice (audit section 5): basic security headers.
    header('X-Content-Type-Options: nosniff');
    header('X-Frame-Options: SAMEORIGIN');
    header('Referrer-Policy: same-origin');
    header("Content-Security-Policy: frame-ancestors 'self'; object-src 'none'; base-uri 'self'");
    // F-12: session cookie flags. Secure whenever the request is HTTPS.
    if (session_status() === PHP_SESSION_NONE) {
        session_set_cookie_params(array(
            'lifetime' => 0,
            'path' => '/',
            'secure' => df_is_https($_SERVER),
            'httponly' => true,
            'samesite' => 'Strict',
        ));
        ini_set('session.use_strict_mode', '1');
        ini_set('session.use_only_cookies', '1');
    }
}

if (session_status() === PHP_SESSION_NONE) {
    session_start();
}

$appRoot = dirname(__DIR__);
require_once $appRoot . '/vendor/autoload.php';

spl_autoload_register(function ($class) use ($appRoot) {
    $prefix = 'DocForge\\';
    if (strpos($class, $prefix) !== 0) {
        return;
    }
    $relative = substr($class, strlen($prefix));
    $parts = explode('\\', $relative);
    $className = array_pop($parts);
    $dirMap = array(
        'KnowledgeLayer' => 'knowledge-layer',
    );
    $dirParts = array();
    foreach ($parts as $part) {
        $dirParts[] = isset($dirMap[$part]) ? $dirMap[$part] : strtolower($part);
    }
    $file = $appRoot . '/' . implode('/', $dirParts) . '/' . $className . '.php';
    if (is_file($file)) {
        require_once $file;
    }
});

$config = require $appRoot . '/config/config.php';

if (!function_exists('df_dispatch_worker')) {
    /**
     * Fire a non-blocking request to api/process.php so a queued job is
     * processed in the background (exec() is disabled on shared hosting).
     * Best-effort: failures are swallowed (the browser kick and status poll retry).
     *
     * F-05: only the per-job HMAC is sent (never the master token), in the POST
     * body (not the URL, so it does not land in access logs), to a configured
     * base URL (app.base_url) rather than the client-supplied Host header.
     * HTTPS is used whenever the base URL or the current request is HTTPS.
     */
    function df_dispatch_worker($jobId, $token)
    {
        global $config;
        $jobToken = hash_hmac('sha256', (string) $jobId, (string) $token);
        $base = isset($config['app']['base_url']) ? rtrim((string) $config['app']['base_url'], '/') : '';
        if ($base !== '') {
            $url = $base . '/api/process.php';
        } else {
            $https = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
                || (isset($_SERVER['SERVER_PORT']) && (int) $_SERVER['SERVER_PORT'] === 443);
            $server = isset($_SERVER['SERVER_NAME']) ? $_SERVER['SERVER_NAME'] : 'localhost';
            $dir = isset($_SERVER['SCRIPT_NAME']) ? rtrim(dirname($_SERVER['SCRIPT_NAME']), '/') : '/api';
            $url = ($https ? 'https://' : 'http://') . $server . $dir . '/process.php';
        }
        $body = http_build_query(array('job_id' => $jobId, 'token' => $jobToken));

        if (function_exists('curl_init')) {
            $ch = curl_init($url);
            curl_setopt_array($ch, array(
                CURLOPT_POST => true,
                CURLOPT_POSTFIELDS => $body,
                CURLOPT_RETURNTRANSFER => true,
                CURLOPT_NOSIGNAL => true,
                CURLOPT_TIMEOUT => 2,
                CURLOPT_CONNECTTIMEOUT => 2,
                CURLOPT_SSL_VERIFYPEER => true,
                CURLOPT_SSL_VERIFYHOST => 2,
            ));
            curl_exec($ch);
            curl_close($ch);
            return true;
        }

        // Fallback: raw socket (TLS when the URL is https).
        $parts = parse_url($url);
        if (!$parts || empty($parts['host'])) {
            return false;
        }
        $tls = isset($parts['scheme']) && $parts['scheme'] === 'https';
        $port = isset($parts['port']) ? (int) $parts['port'] : ($tls ? 443 : 80);
        $path = isset($parts['path']) ? $parts['path'] : '/';
        $errno = 0;
        $errstr = '';
        $fp = @fsockopen(($tls ? 'ssl://' : '') . $parts['host'], $port, $errno, $errstr, 3);
        if (!$fp) {
            return false;
        }
        $req = "POST {$path} HTTP/1.1\r\n";
        $req .= "Host: {$parts['host']}\r\n";
        $req .= "Content-Type: application/x-www-form-urlencoded\r\n";
        $req .= 'Content-Length: ' . strlen($body) . "\r\n";
        $req .= "Connection: Close\r\n\r\n" . $body;
        fwrite($fp, $req);
        stream_set_timeout($fp, 2);
        fgets($fp, 128);
        fclose($fp);
        return true;
    }
}

foreach (array('uploads_tmp', 'reports', 'logs') as $dir) {
    $path = $config['storage'][$dir];
    if (!is_dir($path)) {
        mkdir($path, 0750, true);
    }
}

if (!function_exists('df_audit')) {
    /**
     * F-09 audit trail: who did what, when, from where. One JSON line per event
     * in storage/logs/audit.log, kept apart from the application log.
     * Records ids only: never document content, titles or file names.
     * @param array<string,mixed> $config
     * @param array<string,mixed> $extra
     */
    function df_audit(array $config, $action, array $extra = array())
    {
        $ids = array();
        foreach (array('id', 'job_id') as $k) {
            if (isset($_REQUEST[$k]) && is_scalar($_REQUEST[$k]) && preg_match('/^[0-9A-Za-z]{1,32}$/', (string) $_REQUEST[$k])) {
                $ids[$k] = (string) $_REQUEST[$k];
            }
        }
        if (isset($_POST['ids']) && is_array($_POST['ids'])) {
            $ids['ids'] = array_values(array_map('intval', array_slice($_POST['ids'], 0, 50)));
        }
        $entry = array_merge(array(
            'ts' => date('c'),
            'user' => isset($_SESSION['df_user']) ? (string) $_SESSION['df_user'] : null,
            'ip' => isset($_SERVER['REMOTE_ADDR']) ? $_SERVER['REMOTE_ADDR'] : null,
            'action' => (string) $action,
            'method' => isset($_SERVER['REQUEST_METHOD']) ? $_SERVER['REQUEST_METHOD'] : 'CLI',
        ), $ids, $extra);
        $file = rtrim($config['storage']['logs'], '/') . '/audit.log';
        $max = isset($config['retention']['log_max_bytes']) ? (int) $config['retention']['log_max_bytes'] : 5242880;
        if (is_file($file) && @filesize($file) > $max) {
            @rename($file, $file . '.' . date('Ymd-His'));
        }
        @file_put_contents($file, json_encode($entry) . "\n", FILE_APPEND | LOCK_EX);
    }
}

// F-02: deny by default. Every web request needs a signed-in user, except the
// login/logout pages (DF_AUTH_PUBLIC) and api/process.php, which has its own
// per-job token check. CLI scripts are not affected.
if (PHP_SAPI !== 'cli') {
    $dfScript = isset($_SERVER['SCRIPT_FILENAME']) ? str_replace('\\', '/', $_SERVER['SCRIPT_FILENAME']) : '';
    $dfIsApi = basename(dirname($dfScript)) === 'api';
    $dfIsWorker = $dfIsApi && basename($dfScript) === 'process.php';
    if ($dfIsWorker) {
        // F-05: the master worker token is for CLI/cron only. Over the web the
        // worker accepts only the per-job HMAC, and refuses to run at all when
        // no worker token is configured (fail closed).
        $dfMaster = isset($config['app']['worker_token']) ? (string) $config['app']['worker_token'] : '';
        $dfGiven = isset($_REQUEST['token']) ? (string) $_REQUEST['token'] : '';
        if ($dfMaster === '' || hash_equals($dfMaster, $dfGiven)) {
            http_response_code(403);
            exit('Forbidden');
        }
    }
    if (!defined('DF_AUTH_PUBLIC') && !$dfIsWorker) {
        \DocForge\Core\Auth::enforce($config, $dfIsApi);
    }
    // F-09: record every API call, report view and worker run (ids only).
    $dfName = basename($dfScript, '.php');
    if ($dfIsApi || $dfName === 'view') {
        df_audit($config, $dfIsApi ? 'api.' . $dfName : 'page.' . $dfName);
    }
}

// F-07 fallback for hosts without cron: purge at most hourly on a request,
// only when enabled (retention.purge_on_request). Failures never block a page.
if (PHP_SAPI !== 'cli' && !empty($config['retention']['purge_on_request'])) {
    $dfStamp = rtrim($config['storage']['logs'], '/') . '/.last-purge';
    if (!is_file($dfStamp) || filemtime($dfStamp) < time() - 3600) {
        @touch($dfStamp);
        try {
            \DocForge\Core\Retention::purge(\DocForge\Core\Database::connect($config), $config);
        } catch (\Throwable $e) {
            // best-effort
        }
    }
}

return $config;
