<?php

namespace DocForge\Core;

class Logger
{
    /** @var string */
    private $logDir;

    /** @var int */
    private $maxBytes;

    public function __construct($logDir, $maxBytes = 5242880)
    {
        $this->logDir = rtrim($logDir, '/');
        $this->maxBytes = (int) $maxBytes;
    }

    public function info($message, array $context = array())
    {
        $this->write('INFO', $message, $context);
    }

    public function error($message, array $context = array())
    {
        $this->write('ERROR', $message, $context);
    }

    private function write($level, $message, array $context)
    {
        $line = date('c') . " [$level] $message";
        if (!empty($context)) {
            $line .= ' ' . json_encode($context);
        }
        $line .= "\n";
        $file = $this->logDir . '/docforge.log';
        // F-07: rotate instead of growing forever; rotated files are removed by
        // app/bin/purge.php once retention.logs_days is set.
        if (is_file($file) && @filesize($file) > $this->maxBytes) {
            @rename($file, $file . '.' . date('Ymd-His'));
        }
        file_put_contents($file, $line, FILE_APPEND | LOCK_EX);
    }
}
