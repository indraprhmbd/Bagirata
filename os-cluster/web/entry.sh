#!/bin/sh
set -eu

: "${NODE_NAME:=worker}"

printf '%s\n' "$NODE_NAME" > /www/index.html

exec /usr/sbin/httpd -f -p 80 -h /www
