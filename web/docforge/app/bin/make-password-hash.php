<?php
/**
 * Print a password_hash() for an 'auth' => 'users' entry in config.local.php.
 * Run it yourself; the password is read without echo and never stored.
 *   php app/bin/make-password-hash.php
 */
if (php_sapi_name() !== 'cli') {
    http_response_code(404);
    exit;
}
fwrite(STDERR, 'Password: ');
@shell_exec('stty -echo 2>/dev/null');
$pass = rtrim((string) fgets(STDIN), "\r\n");
@shell_exec('stty echo 2>/dev/null');
fwrite(STDERR, "\n");
if (strlen($pass) < 12) {
    fwrite(STDERR, "Use at least 12 characters.\n");
    exit(1);
}
echo password_hash($pass, PASSWORD_DEFAULT), "\n";
