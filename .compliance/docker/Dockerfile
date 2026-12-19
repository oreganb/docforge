# Local regression harness only. Not used in production.
FROM php:7.4-apache
RUN apt-get update && apt-get install -y --no-install-recommends libzip-dev \
    && docker-php-ext-install pdo_mysql zip \
    && rm -rf /var/lib/apt/lists/*
COPY entrypoint.sh /usr/local/bin/df-entrypoint.sh
RUN chmod +x /usr/local/bin/df-entrypoint.sh
ENTRYPOINT ["/usr/local/bin/df-entrypoint.sh"]
RUN sed -i "s/AllowOverride None/AllowOverride All/" /etc/apache2/apache2.conf && a2enmod rewrite headers
CMD ["apache2-foreground"]
