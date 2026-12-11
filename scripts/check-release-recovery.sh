#!/usr/bin/env bash
# Local ARM64 rehearsal. Use the retained archive and an existing unapproved image.
set -euo pipefail
cd "$(dirname "$0")/.."
archive=${1:?supply the approved platform archive}
other=${2:?supply an existing image with a different runnable manifest}
name=medequiflow-recovery-drill
release() { bash scripts/local-release.sh "$@"; }

# Fail before touching a pre-existing rehearsal.
docker info >/dev/null
if docker container inspect "$name" >/dev/null 2>&1; then
  echo "A recovery drill already exists." >&2
  exit 1
fi
docker image inspect "$other" >/dev/null
if release restore /dev/null; then exit 1; fi
if failure=$(release drill start "$other" 2>&1); then exit 1; fi
[[ "$failure" == *"manifest differs from the approved release"* ]]
release restore "$archive"
release drill start
trap 'release drill stop' EXIT

# Assert the actual live cgroup configuration and guard the equivalent CI declaration.
limits='--memory 1g --memory-swap 1g --cpus 1'
grep -F -- "$limits" .github/workflows/ci.yml >/dev/null
test "$(docker inspect -f '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}} {{.HostConfig.NanoCpus}}' "$name")" = '1073741824 1073741824 1000000000'
test "$(docker inspect -f '{{.Config.User}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.PidsLimit}} {{.HostConfig.CapDrop}} {{.HostConfig.SecurityOpt}}' "$name")" = '10001:10001 true 128 [ALL] [no-new-privileges]'
test "$(docker port "$name" 8000/tcp)" = '127.0.0.1:5198'
test "$(docker inspect -f '{{.Image}}' "$name")" = 'sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa'
(
  cd frontend
  MEDEQUIFLOW_TEST_ORIGIN=http://127.0.0.1:5198 npm run test:e2e -- --grep 'five-screen judge journey' --update-snapshots=none
)
before=$(docker inspect -f '{{.Id}}' "$name")
release drill rollback
test "$(docker inspect -f '{{index .Config.Labels "org.medequiflow.local-release"}}' "$name")" = cp9.4
test "$(docker inspect -f '{{.Id}}' "$name")" != "$before"
release drill health
