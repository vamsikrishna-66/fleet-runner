#!/bin/sh
set -eu
dc() { docker compose "$@"; }
key=$(curl -fsS -X POST -H 'X-Fleet: 1' http://localhost:8080/jobs/slow | tr -d '"')
state() { dc exec -T redis redis-cli --raw HGET "$key" state; }
for i in $(seq 1 10); do
  [ "$(state)" = running ] && break
  sleep 1
done
[ "$(state)" = running ] || exit 1
trap 'dc start redis workers' EXIT
dc kill workers
dc stop redis
dc start redis workers
for i in $(seq 1 40); do
  if [ "$(state)" = passed ]; then
    dc exec -T redis redis-cli LRANGE "$key:events" 0 -1 | grep 'lease expired'
    exit 0
  fi
  sleep 1
done
exit 1
