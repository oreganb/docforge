<?php
// Dummy values for the local throwaway harness only.
return array(
    'db' => array('host' => 'db', 'port' => '3306', 'name' => 'docforge', 'user' => 'docforge', 'pass' => 'dummy-local-only'),
    'app' => array('worker_token' => 'dummy-local-worker-token', 'base_url' => 'http://localhost/web/docforge/home'),
    'auth' => array(
        // password: "harness-pass" (dummy, local harness only)
        'users' => array('tester' => '$2y$12$V2kfDq2z9P8eKtKvs.2uqeffRtLT1JJ6P.6g8MQ5//Op0tsxHqta6'),
    ),
);
