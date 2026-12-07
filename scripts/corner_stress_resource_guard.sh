#!/usr/bin/env bash
# Session-authorized checkpointed sweep: adaptive 22 GiB admission budget,
# 4 GiB host reserve, 24 GiB emergency backstop (December 4, 2026).
# The ordinary validation guard remains unchanged; share its serialization lock.
# This wraps, and never replaces, test_guard.sh / test-session authorization.
set -euo pipefail
if (( $# == 0 )); then
  echo 'Usage: scripts/corner_stress_resource_guard.sh COMMAND [ARG ...]' >&2
  exit 2
fi
if [[ "${NADOC_VALIDATION_SCOPE:-}" == 1 ]]; then
  exec "$@"
fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/.development-artifacts"
exec 9>"$ROOT/.development-artifacts/validation.lock"
flock 9
export NADOC_VALIDATION_SCOPE=1
export PYTEST_XDIST_AUTO_NUM_WORKERS="${PYTEST_XDIST_AUTO_NUM_WORKERS:-4}"
export CMAKE_BUILD_PARALLEL_LEVEL="${CMAKE_BUILD_PARALLEL_LEVEL:-1}"
if command -v systemd-run >/dev/null && systemctl --user show-environment >/dev/null 2>&1; then
  validation_unit="nadoc-corner-stress-$$-$RANDOM.scope"
  # A failing subprocess test must not leave detached children in the desktop.
  trap 'systemctl --user stop "$validation_unit" >/dev/null 2>&1 || true' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  systemd-run --user --scope --quiet --collect --unit="$validation_unit" \
    -p MemoryHigh=infinity -p MemoryMax=24G -p MemorySwapMax=512M -- "$@"
  exit $?
fi
echo 'Validation: no user systemd; serialized workers remain capped, memory limit unavailable.' >&2
exec "$@"
