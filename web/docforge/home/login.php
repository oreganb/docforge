<?php
define('DF_AUTH_PUBLIC', true);
require_once __DIR__ . '/includes/bootstrap-page.php';

use DocForge\Core\Auth;
use DocForge\Core\Csrf;

if (Auth::user($config) !== null) {
    header('Location: index.php', true, 302);
    exit;
}

$error = '';
$configured = Auth::isConfigured($config);
if ($configured && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $token = isset($_POST['csrf_token']) ? $_POST['csrf_token'] : '';
    $user = isset($_POST['username']) ? trim((string) $_POST['username']) : '';
    $pass = isset($_POST['password']) ? (string) $_POST['password'] : '';
    if (!Csrf::validate($token)) {
        $error = 'Your session expired. Please try again.';
    } elseif (Auth::attempt($config, $user, $pass)) {
        if (function_exists('df_audit')) {
            df_audit($config, 'login', array('result' => 'ok'));
        }
        header('Location: index.php', true, 302);
        exit;
    } else {
        if (function_exists('df_audit')) {
            df_audit($config, 'login', array('result' => 'fail'));
        }
        sleep(1);
        $error = 'Sign-in failed.';
    }
}

header('Cache-Control: no-store');
$pageTitle = 'Sign in';
$activeNav = '';
$hideNav = true;
$csrfToken = Csrf::token();
require __DIR__ . '/includes/header.php';
?>
<main class="df-about" id="view-login" style="max-width:420px;margin:8vh auto;">
  <h1 class="h4 mb-3">Sign in to DocForge</h1>
  <?php if (!$configured): ?>
    <div class="alert alert-warning" role="alert">
      Sign-in is not configured on this server. The site stays closed until an
      account is added to <code>config.local.php</code> (see README).
    </div>
  <?php else: ?>
    <?php if ($error !== ''): ?>
      <div class="alert alert-danger" role="alert"><?php echo htmlspecialchars($error); ?></div>
    <?php endif; ?>
    <form method="post" action="login.php" autocomplete="off">
      <input type="hidden" name="csrf_token" value="<?php echo htmlspecialchars($csrfToken); ?>">
      <div class="mb-3">
        <label class="form-label" for="username">Username</label>
        <input class="form-control" id="username" name="username" required>
      </div>
      <div class="mb-3">
        <label class="form-label" for="password">Password</label>
        <input class="form-control" id="password" name="password" type="password" required>
      </div>
      <button class="btn btn-forge" type="submit">Sign in</button>
    </form>
  <?php endif; ?>
  <p class="small mt-3"><a href="privacy.php">Data protection notice</a></p>
</main>
<?php require __DIR__ . '/includes/footer.php'; ?>
