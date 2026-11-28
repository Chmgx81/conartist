#!/bin/sh
# Copy this project onto a Sprite and restart its service.
#
# Usage: ./scripts/deploy.sh <sprite-name>
#
# The project has no third-party dependencies, so there is no install step:
# the archive lands in ~/app and the service restarts from run.sh.
#
# The database lives in ~/data, outside the code directory, because a deploy
# replaces ~/app wholesale. A trainer that forgets the family every time the
# code changes is not a trainer. The first deploy after this change moves an
# existing ~/app/data database up one level instead of deleting it.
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
  set -e
  mkdir -p /home/sprite/data
  if [ -f /home/sprite/app/data/conartist.db ] &&
     [ ! -f /home/sprite/data/conartist.db ]; then
    mv /home/sprite/app/data/conartist.db /home/sprite/data/conartist.db
  fi
  rm -rf /home/sprite/app
  mkdir -p /home/sprite/app
  tar xzf - -C /home/sprite/app
  cat > /home/sprite/app/run.sh <<"RUN"
#!/bin/sh
# Service entrypoint. The app is stdlib-only, so there is nothing to install.
# State is kept outside the code directory so a deploy cannot erase it.
cd /home/sprite/app || exit 1
export CONARTIST_DB=/home/sprite/data/conartist.db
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
