#!/bin/sh
# CreatorPulse Research = niche-finder (MIT, github.com/pandich93/niche-finder), vidIQ-style research, self-hosted.
# Runs inside the gfstudio compose project; reachable only through the studio (PIN protected) at /research/.
set -e
apt-get update -qq && apt-get install -y -qq --no-install-recommends git ca-certificates >/dev/null
NF_COMMIT=bde0dc52916d32ad0f7411b745e00e3dd411e03a
if [ ! -d /nf/.git ]; then git clone -q https://github.com/pandich93/niche-finder.git /nf; fi
cd /nf && git fetch -q --depth 50 origin main || true; git checkout -q $NF_COMMIT || true
pip install -q --no-cache-dir -r backend/requirements.txt
# serve under /pulse/research (relative API base)
sed -i 's#const res = await fetch(path, {#const res = await fetch(location.pathname.replace(/\\/[^/]*$/, "") + path, {#' frontend/ui.js
sed -i 's#href="/api/niche/#href="${location.pathname.replace(/\\/[^/]*$/, "")}/api/niche/#g' frontend/screens/niche.js
# wait for the YouTube API key saved in CreatorPulse Settings (shared volume, read-only)
while true; do
  KEY=$(python -c "import json;print(json.load(open('/shared/pulse/settings.json')).get('api_key',''))" 2>/dev/null || true)
  [ -n "$KEY" ] && break
  echo "waiting for YouTube API key in CreatorPulse Settings..."; sleep 120
done
export YOUTUBE_API_KEY="$KEY" FRONTEND_DIR=/nf/frontend
cd /nf/backend
(while true; do python worker.py || true; sleep 60; done) &
exec python -m uvicorn api:app --host 0.0.0.0 --port 8080
