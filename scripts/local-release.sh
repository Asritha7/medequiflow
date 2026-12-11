#!/usr/bin/env bash
# Operate the authorized Linux ARM64 release on loopback only.
set -euo pipefail
cd "$(dirname "$0")/.."
approved=sha256:004a97b6c03546b74b7352182d5e74a1fcfb72fa8faaf8c4839ec186759e969f
platform_manifest=sha256:04076a35acff1a12be57f49ff2106c5e79f2cf0a2d6848e9189097cd463f3eaa
archive_sha256=3b18a36bb58a9128a01e41b6a614b4b6fd015d98cd5b7d7c9cdd296fe7d2d586
name=medequiflow-local
label=org.medequiflow.local-release
origin=http://127.0.0.1:5173

# Resolve the mutable rebuild tag once and run only its verified immutable ID.
verified_image() {
  local id
  id=$(docker image inspect -f '{{.Id}}' "$1") || return 1
  if [[ $(docker image inspect --platform linux/arm64 -f '{{.Id}}' "$id") != "$platform_manifest" ]]; then
    echo "ARM64 manifest differs from the approved release." >&2
    return 1
  fi
  echo "$id"
}

release_id() {
  local ref
  for ref in "$approved" "$platform_manifest" medequiflow:local-rebuild; do
    if docker image inspect "$ref" >/dev/null 2>&1; then
      verified_image "$ref"
      return
    fi
  done
  echo "No approved local image available. Restore the verified recovery archive." >&2
  return 1
}

restore() (
  # Verify a private copy so Docker reads precisely the bytes checked here.
  local dir
  dir=$(mktemp -d)
  trap 'rm -rf "$dir"' EXIT
  cp -- "$1" "$dir/platform.tar"
  (cd "$dir" && echo "$archive_sha256  platform.tar" | shasum -a 256 -c -)
  docker image load -i "$dir/platform.tar"
  verified_image "$platform_manifest"
)

owned() {
  local version
  version=$(docker inspect --type container -f "{{index .Config.Labels \"$label\"}}" "$name")
  [[ "$version" == cp9.6 || "$version" == cp9.4 ]]
}

health() {
  owned || return 1
  [[ $(docker inspect -f '{{.State.Health.Status}}' "$name") == healthy ]] || return 1
  curl --noproxy '*' -fsS --max-time 5 "$origin/api/health" || return 1
  echo
}

start() {
  local version=$1 image
  image=$(verified_image "$2")
  docker run -d --rm --pull never --platform linux/arm64 --name "$name" \
    --label "$label=$version" -p "${origin#http://}:8000" \
    --read-only --cap-drop ALL --security-opt no-new-privileges \
    --tmpfs /tmp:rw,noexec,nosuid,size=16m --memory 1g --memory-swap 1g \
    --cpus 1 --pids-limit 128 --log-driver local --log-opt max-size=1m \
    --log-opt max-file=3 --stop-timeout 40 "$image"
  for _ in {1..45}; do
    if health 2>/dev/null; then return; fi
    sleep 1
  done
  echo "Health check failed for $name. Inspect docker logs before restarting." >&2
  return 1
}

stop() {
  owned
  docker stop -t 40 "$name"
}

# The rehearsal uses the same start, stop and rollback functions as the live release.
if [[ ${1:-} == drill ]]; then
  name=medequiflow-recovery-drill
  origin=http://127.0.0.1:5198
  shift
  case "${1:-}" in
    start) start cp9.6 "${2:-$platform_manifest}"; exit ;;
    health|rollback|stop) ;;
    *) exit 2 ;;
  esac
fi

case "${1:-}" in
  build) docker build --platform linux/arm64 -t medequiflow:local-rebuild . ;;
  restore) restore "${2:?supply the approved platform archive}" ;;
  start) start cp9.6 "$(release_id)" ;;
  health) health ;;
  stop) stop ;;
  rollback)
    # CP 9.6 promotes the existing CP 9.4 image without changing its bytes.
    rollback_image=$(release_id)
    stop
    start cp9.4 "$rollback_image"
    ;;
  *) echo "Usage: $0 {build|restore ARCHIVE|start|health|stop|rollback|drill ACTION}" >&2; exit 2 ;;
esac
