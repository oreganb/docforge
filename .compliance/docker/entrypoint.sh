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
cp /harness/config.local.php "$DST/app/config/config.local.php"
mkdir -p "$DST/storage/uploads-tmp" "$DST/storage/reports" "$DST/storage/logs"
chown -R www-data:www-data "$DST/storage"
# Root redirect like the live site (/ -> /web/docforge/home/index.php)
printf '<?php header("Location: /web/docforge/home/index.php", true, 302);\n' > /var/www/html/index.php
exec "$@"
