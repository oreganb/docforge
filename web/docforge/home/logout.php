<?php
define('DF_AUTH_PUBLIC', true);
require_once __DIR__ . '/includes/bootstrap-page.php';

use DocForge\Core\Auth;
use DocForge\Core\Csrf;

// Logout is state-changing: POST with CSRF only.
if ($_SERVER['REQUEST_METHOD'] === 'POST'
    && Csrf::validate(isset($_POST['csrf_token']) ? $_POST['csrf_token'] : '')) {
    if (function_exists('df_audit') && Auth::user($config) !== null) {
        df_audit($config, 'logout', array());
    }
    Auth::logout();
}
header('Location: login.php', true, 302);
exit;
