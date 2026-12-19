<?php
// F-07 check, run inside the harness container only (synthetic rows/files).
$config = require '/var/www/html/web/docforge/app/core/bootstrap.php';
$pdo = \DocForge\Core\Database::connect($config);
$rep = $config['storage']['reports'];
function seed($pdo, $rep, $id) {
    file_put_contents("$rep/$id.md", "synthetic");
    file_put_contents("$rep/$id.json", "{}");
    $pdo->prepare("INSERT INTO df_jobs (id,state,percent,created_at,updated_at) VALUES (?, 'complete', 100, NOW() - INTERVAL 40 DAY, NOW() - INTERVAL 40 DAY)")->execute(array($id));
    $pdo->prepare("INSERT INTO df_job_uploads (job_id,file_path,fingerprint,source_name,source_type,size_bytes,mime,created_at) VALUES (?, '/nonexistent', REPEAT('a',64), 'synthetic.md', 'md', 1, 'text/plain', NOW() - INTERVAL 40 DAY)")->execute(array($id));
    $pdo->prepare("INSERT INTO df_reports (job_id,fingerprint,title,source_name,source_type,size_bytes,excerpt,knowledge_score,md_path,json_path,created_at) VALUES (?, REPEAT('a',64), 'Synthetic old', 'synthetic.md', 'md', 1, '', 1, ?, ?, NOW() - INTERVAL 40 DAY)")->execute(array($id, "reports/$id.md", "reports/$id.json"));
    $rid = (int) $pdo->lastInsertId();
    $pdo->prepare("INSERT INTO df_report_keyphrases (report_id, phrase, score) VALUES (?, 'synthetic', 1)")->execute(array($rid));
    return $rid;
}
$id = '01ZZZZZZZZZZZZZZZZZZZZZZZZ';
$orphan = '01YYYYYYYYYYYYYYYYYYYYYYYY';
$rid = seed($pdo, $rep, $id);
$pdo->prepare("INSERT INTO df_jobs (id,state,percent,error,created_at,updated_at) VALUES (?, 'failed', 0, 'synthetic', NOW() - INTERVAL 40 DAY, NOW() - INTERVAL 40 DAY)")->execute(array($orphan));
$oldLog = $config['storage']['logs'] . '/docforge.log.20000101-000000';
file_put_contents($oldLog, "synthetic\n"); touch($oldLog, time() - 40 * 86400);

$count = function ($sql, $p) use ($pdo) { $s = $pdo->prepare($sql); $s->execute($p); return (int) $s->fetchColumn(); };

// 1) Defaults: nothing deleted.
$d = \DocForge\Core\Retention::purge($pdo, $config);
$keep = $d['reports'] === 0 && $d['jobs'] === 0 && $d['logs'] === 0 && is_file("$rep/$id.md") && is_file($oldLog);
echo 'defaults_keep=' . ($keep ? 1 : 0) . "\n";

// 2) With periods set: report files + rows + job rows + orphan job + old log gone.
$cfg = $config;
$cfg['retention']['reports_days'] = 30; $cfg['retention']['jobs_days'] = 30; $cfg['retention']['logs_days'] = 30;
$d = \DocForge\Core\Retention::purge($pdo, $cfg);
$gone = !is_file("$rep/$id.md") && !is_file("$rep/$id.json")
    && $count('SELECT COUNT(*) FROM df_reports WHERE id = ?', array($rid)) === 0
    && $count('SELECT COUNT(*) FROM df_report_keyphrases WHERE report_id = ?', array($rid)) === 0
    && $count('SELECT COUNT(*) FROM df_jobs WHERE id IN (?, ?)', array($id, $orphan)) === 0
    && $count('SELECT COUNT(*) FROM df_job_uploads WHERE job_id = ?', array($id)) === 0
    && !is_file($oldLog);
echo 'configured_purge=' . ($gone ? 1 : 0) . "\n";

// 3) Log rotation.
$l = new \DocForge\Core\Logger($config['storage']['logs'], 10);
$l->info('synthetic one'); $l->info('synthetic two');
echo 'rotated=' . (count(glob($config['storage']['logs'] . '/docforge.log.*')) > 0 ? 1 : 0) . "\n";
