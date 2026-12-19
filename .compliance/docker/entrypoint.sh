#!/bin/sh
# Copy the mounted source (read-only) into a nested layout that mirrors the
# live site: <docroot>/web/docforge/{home,app,storage,css,js,images}.
# The real config.local.php and any local storage content are NEVER copied;
# a dummy config pointing at the throwaway DB container is written instead.
set -e
DST=/var/www/html/web/docforge
rm -rf /var/www/html/web && mkdir -p "$DST"
cd /src/web/docforge
tar cf - --exclude='app/config/config.local.php' --exclude='storage/uploads-tmp/*' \
    --exclude='storage/reports/*' --exclude='storage/logs/*' home app css js images storage \
    | tar xf - -C "$DST"
if [ "${DF_LAYOUT:-nested}" = "flat" ]; then
  # Flat deploy layout (deploy-ftp.py): home/* and app/, css/, ... side by side.
  cd "$DST" && mv home/* home/.[!.]* . 2>/dev/null || true; rmdir home 2>/dev/null || true
  mkdir -p /var/www/html/web/docforge/_flat && mv /var/www/html/web/docforge/* /var/www/html/web/docforge/_flat/ 2>/dev/null || true
  mv /var/www/html/web/docforge/_flat /var/www/html/web/docforge/home
  DST=/var/www/html/web/docforge/home
  # Test convenience only: expose the same files at the nested paths the suite uses.
  for d in app js storage; do ln -s "home/$d" "/var/www/html/web/docforge/$d"; done
fi
cp /harness/config.local.php "$DST/app/config/config.local.php"
mkdir -p "$DST/storage/uploads-tmp" "$DST/storage/reports" "$DST/storage/logs"
chown -R www-data:www-data "$DST/storage"
# Root redirect like the live site (/ -> /web/docforge/home/index.php)
printf '<?php header("Location: /web/docforge/home/index.php", true, 302);\n' > /var/www/html/index.php
exec "$@"
