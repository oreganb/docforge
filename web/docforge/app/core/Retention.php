<?php

namespace DocForge\Core;

/**
 * Retention purge (F-07). Every period comes from config 'retention' and is
 * OFF (null) until Brian sets it: nothing is deleted by default.
 *
 *   reports_days  report files (.md/.json) + df_reports and its substrate rows
 *                 + the job rows (df_jobs, df_job_uploads) for that report
 *   jobs_days     df_jobs / df_job_uploads rows with no report (failed, orphaned)
 *   logs_days     rotated log files (storage/logs/*.log.*)
 *   uploads       temp uploads older than limits.upload_sweep_seconds
 */
class Retention
{
    /**
     * @param array<string,mixed> $config
     * @return array<string,int> counts of what was removed
     */
    public static function purge(\PDO $pdo, array $config)
    {
        $r = isset($config['retention']) && is_array($config['retention']) ? $config['retention'] : array();
        $out = array('reports' => 0, 'jobs' => 0, 'logs' => 0, 'uploads' => 0);

        $days = self::days($r, 'reports_days');
        if ($days !== null) {
            $stmt = $pdo->prepare('SELECT id, job_id, md_path, json_path FROM df_reports WHERE created_at < (NOW() - INTERVAL ? DAY)');
            $stmt->execute(array($days));
            foreach ($stmt->fetchAll(\PDO::FETCH_ASSOC) as $row) {
                self::deleteReport($pdo, $config, $row);
                $out['reports']++;
            }
        }

        $days = self::days($r, 'jobs_days');
        if ($days !== null) {
            $stmt = $pdo->prepare(
                'SELECT j.id FROM df_jobs j LEFT JOIN df_reports r ON r.job_id = j.id
                 WHERE r.id IS NULL AND j.state <> \'running\' AND j.updated_at < (NOW() - INTERVAL ? DAY)'
            );
            $stmt->execute(array($days));
            foreach ($stmt->fetchAll(\PDO::FETCH_COLUMN) as $jobId) {
                $u = $pdo->prepare('SELECT file_path FROM df_job_uploads WHERE job_id = ?');
                $u->execute(array($jobId));
                $fp = $u->fetchColumn();
                if ($fp && strpos($fp, rtrim($config['storage']['uploads_tmp'], '/') . '/') === 0 && is_file($fp)) {
                    @unlink($fp);
                }
                $pdo->prepare('DELETE FROM df_job_uploads WHERE job_id = ?')->execute(array($jobId));
                $pdo->prepare('DELETE FROM df_jobs WHERE id = ?')->execute(array($jobId));
                $out['jobs']++;
            }
        }

        $days = self::days($r, 'logs_days');
        if ($days !== null) {
            $cutoff = time() - $days * 86400;
            foreach ((array) glob(rtrim($config['storage']['logs'], '/') . '/*.log.*') as $f) {
                if (is_file($f) && filemtime($f) < $cutoff) {
                    @unlink($f);
                    $out['logs']++;
                }
            }
        }

        if (!empty($r['sweep_uploads'])) {
            $cutoff = time() - (int) $config['limits']['upload_sweep_seconds'];
            foreach ((array) glob(rtrim($config['storage']['uploads_tmp'], '/') . '/*') as $f) {
                if (is_file($f) && filemtime($f) < $cutoff) {
                    @unlink($f);
                    $out['uploads']++;
                }
            }
        }
        return $out;
    }

    /**
     * Delete one report everywhere: .md/.json files, df_reports and substrate
     * rows, and its job rows (df_jobs, df_job_uploads). Used by the retention
     * purge and by app/bin/find-subject.php --erase (F-14).
     * @param array<string,mixed> $config
     * @param array<string,mixed> $row needs id, job_id, md_path, json_path
     */
    public static function deleteReport(\PDO $pdo, array $config, array $row)
    {
        $storageRoot = dirname(rtrim($config['storage']['reports'], '/')) . '/';
        foreach (array('md_path', 'json_path') as $col) {
            $rel = isset($row[$col]) ? (string) $row[$col] : '';
            if ($rel !== '' && strpos($rel, '..') === false && is_file($storageRoot . $rel)) {
                @unlink($storageRoot . $rel);
            }
        }
        $pdo->beginTransaction();
        try {
            foreach (array('df_report_keyphrases', 'df_report_entities', 'df_report_references') as $t) {
                $pdo->prepare("DELETE FROM $t WHERE report_id = ?")->execute(array($row['id']));
            }
            $pdo->prepare('DELETE FROM df_reports WHERE id = ?')->execute(array($row['id']));
            $pdo->prepare('DELETE FROM df_job_uploads WHERE job_id = ?')->execute(array($row['job_id']));
            $pdo->prepare('DELETE FROM df_jobs WHERE id = ?')->execute(array($row['job_id']));
            $pdo->commit();
        } catch (\Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            throw $e;
        }
    }

    /** @param array<string,mixed> $r */
    private static function days(array $r, $key)
    {
        if (!isset($r[$key]) || $r[$key] === null || $r[$key] === '') {
            return null;
        }
        $d = (int) $r[$key];
        return $d > 0 ? $d : null;
    }
}
