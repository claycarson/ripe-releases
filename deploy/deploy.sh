#!/bin/zsh
# Install or update ripe-join on the droplet (ssh ocean). Safe to re-run: it never touches
# /etc/ripe-join.env past creating it with a fresh feed token.
set -euo pipefail
here=${0:A:h}
ssh ocean 'mkdir -p /opt/ripe-join'
scp -q "$here/join.py" ocean:/opt/ripe-join/join.py
scp -q "$here/ripe-join.service" ocean:/etc/systemd/system/ripe-join.service
ssh ocean 'test -f /etc/ripe-join.env || { umask 077; printf "RIPE_JOIN_FEED_TOKEN=%s\nRIPE_JOIN_GITHUB_REPO=claycarson/ripe-requests\n" "$(openssl rand -hex 16)" > /etc/ripe-join.env; }'
if ! ssh ocean 'test -f /etc/nginx/sites-available/ripe.clay.lol'; then
  scp -q "$here/nginx-ripe.clay.lol.conf" ocean:/etc/nginx/sites-available/ripe.clay.lol
  ssh ocean 'ln -sf /etc/nginx/sites-available/ripe.clay.lol /etc/nginx/sites-enabled/ripe.clay.lol && nginx -t && systemctl reload nginx && certbot --nginx -d ripe.clay.lol --non-interactive --redirect'
fi
ssh ocean 'systemctl daemon-reload && systemctl enable --now ripe-join && systemctl restart ripe-join && systemctl is-active ripe-join'
