<?php
/**
 * CLI-only schema installer (replaces the old web install.php, F-03).
 * Reads DB settings from config.php / config.local.php / DOCFORGE_DB_* env.
 *
 *   php app/bin/install-schema.php            # create missing tables (schema.sql)
 *   php app/bin/install-schema.php --charset  # convert df_ tables to utf8mb4
 *
 * Never expose this file over the web; app/ is denied by .htaccess.
 */

if (php_sapi_name() !== 'cli') {
    http_response_code(404);
    exit;
}

$config = require __DIR__ . '/../config/config.php';
$db = $config['db'];

try {
    $dsn = sprintf('mysql:host=%s;port=%s;dbname=%s;charset=utf8mb4', $db['host'], $db['port'], $db['name']);
    $pdo = new PDO($dsn, $db['user'], $db['pass'], array(PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION));
} catch (Exception $e) {
    fwrite(STDERR, "DB connect failed.\n");
    exit(1);
}

if (in_array('--charset', $argv, true)) {
    $tables = array('df_jobs', 'df_job_uploads', 'df_reports',
        'df_report_keyphrases', 'df_report_entities', 'df_report_references');
    foreach ($tables as $t) {
        try {
            $pdo->exec('ALTER TABLE `' . $t . '` CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci');
            echo "OK   $t\n";
        } catch (Exception $e) {
            echo "FAIL $t\n";
        }
    }
    exit(0);
}

$sql = file_get_contents(__DIR__ . '/../config/schema.sql');
$statements = array_filter(array_map('trim', preg_split('/;\s*(?:\r?\n|$)/', $sql)));
foreach ($statements as $stmt) {
    $lines = array_filter(explode("\n", $stmt), function ($l) {
        return strpos(ltrim($l), '--') !== 0;
    });
    $stmt = trim(implode("\n", $lines));
    if ($stmt !== '') {
        $pdo->exec($stmt);
    }
}
echo "Schema installed. Tables:\n";
foreach ($pdo->query('SHOW TABLES')->fetchAll(PDO::FETCH_COLUMN) as $t) {
    echo " - $t\n";
}
