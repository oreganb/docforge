<?php
/**
 * Find (and optionally erase) everything held about one person or identifier
 * (F-14: data subject access and erasure requests).
 *
 *   php app/bin/find-subject.php "Jane Example"            # list matches (ids + counts only)
 *   php app/bin/find-subject.php "Jane Example" --erase --yes
 *
 * Searches report files (.md/.json), report titles/excerpts/file names,
 * references, job file names and job error text. Prints ids and counts only,
 * never the matching text. --erase deletes each matching report everywhere
 * (files, report rows, job rows) and job rows that match. Log lines hold ids
 * only (audit) or stage names/errors (app log); rotate or purge them separately.
 */
if (php_sapi_name() !== 'cli') {
    http_response_code(404);
    exit;
}
$term = isset($argv[1]) ? trim($argv[1]) : '';
if (mb_strlen($term) < 3) {
    fwrite(STDERR, "Usage: php find-subject.php \"<name or identifier, 3+ chars>\" [--erase --yes]\n");
    exit(1);
}
$erase = in_array('--erase', $argv, true);
if ($erase && !in_array('--yes', $argv, true)) {
    fwrite(STDERR, "Refusing to erase without --yes.\n");
    exit(1);
}

$config = require __DIR__ . '/../core/bootstrap.php';
$pdo = \DocForge\Core\Database::connect($config);
$storageRoot = dirname(rtrim($config['storage']['reports'], '/')) . '/';
$like = '%' . str_replace(array('\\', '%', '_'), array('\\\\', '\\%', '\\_'), $term) . '%';

$reports = array();
$rows = $pdo->query('SELECT id, job_id, title, source_name, excerpt, md_path, json_path FROM df_reports')->fetchAll(PDO::FETCH_ASSOC);
foreach ($rows as $row) {
    $hit = false;
    foreach (array('title', 'source_name', 'excerpt') as $c) {
        if (mb_stripos((string) $row[$c], $term) !== false) {
            $hit = true;
        }
    }
    foreach (array('md_path', 'json_path') as $c) {
        $f = $storageRoot . $row[$c];
        if (!$hit && $row[$c] !== '' && strpos($row[$c], '..') === false && is_file($f)
            && mb_stripos((string) file_get_contents($f), $term) !== false) {
            $hit = true;
        }
    }
    if ($hit) {
        $reports[(int) $row['id']] = $row;
    }
}
$st = $pdo->prepare('SELECT DISTINCT r.id, r.job_id, r.md_path, r.json_path FROM df_report_references x JOIN df_reports r ON r.id = x.report_id WHERE x.raw LIKE ?');
$st->execute(array($like));
foreach ($st->fetchAll(PDO::FETCH_ASSOC) as $row) {
    $reports[(int) $row['id']] = $row;
}
$st = $pdo->prepare('SELECT j.id FROM df_jobs j LEFT JOIN df_job_uploads u ON u.job_id = j.id
    LEFT JOIN df_reports r ON r.job_id = j.id WHERE r.id IS NULL AND (u.source_name LIKE ? OR j.error LIKE ?)');
$st->execute(array($like, $like));
$jobs = $st->fetchAll(PDO::FETCH_COLUMN);

echo 'reports=' . count($reports) . ' ids=' . implode(',', array_keys($reports)) . "\n";
echo 'jobs_without_report=' . count($jobs) . ' ids=' . implode(',', $jobs) . "\n";

if ($erase) {
    foreach ($reports as $row) {
        \DocForge\Core\Retention::deleteReport($pdo, $config, $row);
    }
    foreach ($jobs as $jobId) {
        $pdo->prepare('DELETE FROM df_job_uploads WHERE job_id = ?')->execute(array($jobId));
        $pdo->prepare('DELETE FROM df_jobs WHERE id = ?')->execute(array($jobId));
    }
    if (function_exists('df_audit')) {
        df_audit($config, 'cli.erase_subject', array('reports' => count($reports), 'jobs' => count($jobs)));
    }
    echo "erased\n";
}
