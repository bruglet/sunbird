#!/bin/sh
set -eu

while [ "${1:-}" = --no-runtime ] || [ "${1:-}" = --gate-only ]; do
   export SUNBIRD_GATE_ONLY=1
   shift
done

export SUNBIRD=/app/bin/sunbird

if [ -r /app/share/sunbird/discord-version ]; then
   SUNBIRD_DISCORD_VERSION=$(tr -d '\r\n' < /app/share/sunbird/discord-version)
   export SUNBIRD_DISCORD_VERSION
fi

export LD_PRELOAD="/app/lib/libphoenix.so${LD_PRELOAD:+:$LD_PRELOAD}"

exe=
if [ -f /app/extra/bin/discord-phoenix ] && [ -x /app/extra/bin/discord-phoenix ]; then
   exe=/app/extra/bin/discord-phoenix
else
   for candidate in /app/extra/bin/Discord*; do
      if [ -f "$candidate" ] && [ -x "$candidate" ]; then
         exe=$candidate
         break
      fi
   done
fi

if [ -z "$exe" ]; then
   echo "Sunbird: Discord Phoenix executable not found under /app/extra/bin" >&2
   exit 1
fi

exec "$exe" "$@"
