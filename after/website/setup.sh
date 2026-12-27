#!/bin/bash
# Runs once when a server starts. It installs a small website that only speaks encrypted.
set -euo pipefail

dnf install -y -q nginx openssl

# A certificate for the short way from the load balancer to this server.
mkdir -p /etc/nginx/own
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=kelip-web" \
  -keyout /etc/nginx/own/key.pem -out /etc/nginx/own/cert.pem 2>/dev/null
chmod 600 /etc/nginx/own/key.pem

cat > /usr/share/nginx/html/index.html <<'PAGE'
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Kelip Lighting</title>
<h1>Kelip Lighting</h1>
<p>Lamps for homes and shops. This is a made-up company.</p>
</html>
PAGE

cat > /etc/nginx/nginx.conf <<'CONF'
user nginx;
worker_processes auto;
error_log /var/log/nginx/error.log;
pid /run/nginx.pid;

events {}

http {
  include /etc/nginx/mime.types;
  access_log /var/log/nginx/access.log;
  server_tokens off;

  server {
    listen 443 ssl;
    ssl_certificate     /etc/nginx/own/cert.pem;
    ssl_certificate_key /etc/nginx/own/key.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;
    root /usr/share/nginx/html;

    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header Content-Security-Policy   "default-src 'none'; frame-ancestors 'none'" always;
    add_header X-Content-Type-Options    "nosniff" always;
  }
}
CONF

nginx -t
systemctl enable --now nginx
