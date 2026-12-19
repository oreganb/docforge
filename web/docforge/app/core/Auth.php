<?php

namespace DocForge\Core;

/**
 * Interim authentication (F-02): deny by default.
 *
 * Accounts live in config.local.php (never in git) as
 *   'auth' => array('users' => array('<username>' => '<password_hash() output>'))
 * Generate a hash with: php app/bin/make-password-hash.php
 *
 * UCC SSO with MFA is the target; this is the interim control named in the
 * fix plan until that decision is made.
 */
class Auth
{
    /** @param array<string,mixed> $config */
    public static function users(array $config)
    {
        $users = isset($config['auth']['users']) && is_array($config['auth']['users'])
            ? $config['auth']['users'] : array();
        // Drop entries that are not real password hashes (placeholders, blanks).
        return array_filter($users, function ($hash) {
            return is_string($hash) && strpos($hash, '$') === 0 && strlen($hash) >= 50;
        });
    }

    /** @param array<string,mixed> $config */
    public static function isConfigured(array $config)
    {
        return count(self::users($config)) > 0;
    }

    /** @param array<string,mixed> $config */
    public static function user(array $config)
    {
        if (empty($_SESSION['df_user'])) {
            return null;
        }
        $idle = isset($config['auth']['idle_seconds']) ? (int) $config['auth']['idle_seconds'] : 7200;
        $last = isset($_SESSION['df_seen']) ? (int) $_SESSION['df_seen'] : 0;
        if ($idle > 0 && time() - $last > $idle) {
            self::logout();
            return null;
        }
        $users = self::users($config);
        if (!isset($users[$_SESSION['df_user']])) {
            self::logout(); // account removed from config
            return null;
        }
        $_SESSION['df_seen'] = time();
        return (string) $_SESSION['df_user'];
    }

    /** @param array<string,mixed> $config */
    public static function attempt(array $config, $username, $password)
    {
        $users = self::users($config);
        $username = (string) $username;
        // Verify against a dummy hash for unknown users so timing does not reveal them.
        $hash = isset($users[$username]) ? $users[$username]
            : '$2y$10$iKlTcVz7NS6NxVKlay/c6ukYxIgj3PNpK/mzBXE.U3ZMLYXMdzSLm';
        $ok = password_verify((string) $password, $hash) && isset($users[$username]);
        if ($ok) {
            session_regenerate_id(true);
            $_SESSION['df_user'] = $username;
            $_SESSION['df_seen'] = time();
        }
        return $ok;
    }

    public static function logout()
    {
        unset($_SESSION['df_user'], $_SESSION['df_seen']);
        if (session_status() === PHP_SESSION_ACTIVE) {
            session_regenerate_id(true);
        }
    }

    /**
     * Gate a web request. API scripts get 401 JSON; pages are sent to login.php.
     * @param array<string,mixed> $config
     */
    public static function enforce(array $config, $isApi)
    {
        if (self::user($config) !== null) {
            return;
        }
        if ($isApi) {
            http_response_code(401);
            header('Content-Type: application/json; charset=utf-8');
            header('Cache-Control: no-store');
            echo json_encode(array('ok' => false, 'error' => 'Sign in required'));
            exit;
        }
        header('Cache-Control: no-store');
        header('Location: login.php', true, 302);
        exit;
    }
}
