<footer class="df-footer">
  <div class="df-footer-inner">
    <span class="df-copy">&copy; 2026 Brian O&rsquo;Regan</span>
    <nav class="df-footer-links" aria-label="Footer">
      <a href="about.php">About</a>
      <a href="privacy.php">Data protection</a>
      <a href="docforge_cite.php">Forge Cite</a>
      <a href="docforge_redact.php">Forge Redact</a>
      <a href="library.php">Library</a>
      <?php if (!empty($_SESSION['df_user'])): ?>
      <form method="post" action="logout.php" class="d-inline">
        <input type="hidden" name="csrf_token" value="<?php echo htmlspecialchars(\DocForge\Core\Csrf::token()); ?>">
        <button type="submit" class="btn btn-link p-0 align-baseline">Sign out</button>
      </form>
      <?php endif; ?>
    </nav>
  </div>
</footer>
<script src="<?php echo isset($assetBase) ? $assetBase : '../'; ?>js/bootstrap.bundle.min.js"></script>
<?php if (!empty($pageScript)): ?>
<script src="<?php echo $assetBase; ?>js/<?php echo $pageScript; ?>"></script>
<?php endif; ?>
<script>
window.addEventListener('scroll', function () {
  var nav = document.getElementById('nav');
  if (nav) nav.classList.toggle('scrolled', window.scrollY > 8);
});
</script>
</body>
</html>
