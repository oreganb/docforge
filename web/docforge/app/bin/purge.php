<?php
/**
 * Retention purge (F-07). Deletes only what config 'retention' enables.
 * Cron (daily): 15 3 * * * php /path/to/web/docforge/app/bin/purge.php
 * Prints counts only, never content or file names.
 */
if (php_sapi_name() !== 'cli') {
    http_response_code(404);
    exit;
}
$config = require __DIR__ . '/../core/bootstrap.php';
$pdo = \DocForge\Core\Database::connect($config);
$out = \DocForge\Core\Retention::purge($pdo, $config);
@touch(rtrim($config['storage']['logs'], '/') . '/.last-purge');
echo json_encode($out), "\n";
