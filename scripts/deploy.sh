#!/bin/sh
# Copy this project onto a Sprite and restart its service.
#
# Usage: ./scripts/deploy.sh <sprite-name>
#
# The project has no third-party dependencies, so there is no install step:
# the archive lands in ~/app and the service restarts from run.sh.
set -eu

sprite="${1:?usage: deploy.sh <sprite-name>}"
root="$(cd "$(dirname "$0")/.." && pwd)"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

tar czf "$work/app.tgz" \
  -C "$root" \
  --exclude=.venv --exclude=.git --exclude=.pytest_cache \
  --exclude=.ruff_cache --exclude=.mypy_cache --exclude=__pycache__ \
  --exclude=data .

sprite exec -s "$sprite" --stdin -- bash -lc '
  rm -rf /home/sprite/app
  mkdir -p /home/sprite/app
  tar xzf - -C /home/sprite/app
  cat > /home/sprite/app/run.sh <<"RUN"
#!/bin/sh
# Service entrypoint. The app is stdlib-only, so there is nothing to install.
cd /home/sprite/app || exit 1
exec python3 -m conartist.app
RUN
  chmod +x /home/sprite/app/run.sh
' < "$work/app.tgz"

sprite exec -s "$sprite" --no-stdin -- bash -lc '
  sprite-env services restart conartist 2>/dev/null ||
    sprite-env services create conartist \
      --cmd /home/sprite/app/run.sh --http-port 8080 --dir /home/sprite/app
'

echo "deployed to $sprite"
