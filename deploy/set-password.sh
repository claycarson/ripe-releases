#!/bin/zsh
# Set the password the Ripe page asks for. It's typed here, hashed locally, and only the
# sha256 goes to the droplet (/etc/ripe-join.env). Run with no arguments.
set -euo pipefail
read -rs "pw?New TestFlight password: "; echo
[[ -n "$pw" ]] || { echo "set-password: empty password"; exit 1; }
hash=$(print -rn -- "$pw" | python3 -c 'import sys,hashlib; print(hashlib.sha256(sys.stdin.read().strip().encode()).hexdigest())')
ssh ocean "sed -i '/^RIPE_JOIN_PASSWORD_SHA256=/d' /etc/ripe-join.env && echo RIPE_JOIN_PASSWORD_SHA256=$hash >> /etc/ripe-join.env && systemctl restart ripe-join"
echo "Password set. ripe-join restarted."
