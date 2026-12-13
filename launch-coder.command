#!/bin/bash

set -euo pipefail

LAUNCHER_PATH="$(realpath "$0")"
PROFILE_DIR="$(dirname "$LAUNCHER_PATH")"
source "$PROFILE_DIR/scripts/profile.sh"

usage() {
  printf 'Usage: %s [--backend local|splash] [project-directory] [-- OpenCode options]\n' "$0"
  printf '       %s [--backend local|splash] --doctor [--require-live] [project-directory]\n' "$0"
  printf 'The default is Qwen4 on Apple M3 or newer with 64 GiB or more and macOS 26.4 or later. Other Macs use LM Studio.\n'
}

RUN_DOCTOR=0
REQUIRE_LIVE=0
while (( $# > 0 )); do
  case "$1" in
    --help|-h) usage; exit 0 ;;
    --backend)
      if (( $# < 2 )); then
        printf 'The --backend option requires local or splash.\n' >&2
        exit 2
      fi
      INFERENCE_BACKEND="$2"
      shift 2
      ;;
    --backend=*) INFERENCE_BACKEND="${1#*=}"; shift ;;
    --doctor) RUN_DOCTOR=1; shift ;;
    --require-live) REQUIRE_LIVE=1; shift ;;
    --) break ;;
    -*) printf 'Unknown launcher option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    *) break ;;
  esac
done
select_default_backend
case "$INFERENCE_BACKEND" in
  local|splash) ;;
  *) printf 'Unknown backend: %s. Choose local or splash.\n' "$INFERENCE_BACKEND" >&2; exit 2 ;;
esac
if [[ "$RUN_DOCTOR" -eq 1 ]]; then
  if [[ "$REQUIRE_LIVE" -eq 1 ]]; then
    exec /bin/bash "$PROFILE_DIR/doctor.command" --backend "$INFERENCE_BACKEND" --require-live "$@"
  fi
  exec /bin/bash "$PROFILE_DIR/doctor.command" --backend "$INFERENCE_BACKEND" "$@"
fi
if [[ "$REQUIRE_LIVE" -eq 1 ]]; then
  printf 'Use --require-live with --doctor.\n' >&2
  exit 2
fi

initialize_inference_backend "$INFERENCE_BACKEND"
if [[ "$INFERENCE_BACKEND" == "local" && "$HARDWARE_PROFILE_SUPPORTED" -ne 1 ]]; then
  printf 'QwenOC requires at least %s GiB of physical memory; detected %s GiB.\n' \
    "$MIN_SUPPORTED_MEMORY_GIB" "${DETECTED_MEMORY_GIB:-unknown}" >&2
  exit 2
fi

if [[ -n "${1:-}" && "${1:-}" != "--" ]]; then
  PROJECT_DIR="$1"
  shift
elif [[ "${0##*/}" == qwen-coder || "${0##*/}" == qwen-oc ]]; then
  PROJECT_DIR="$PWD"
else
  CURRENT_REPO="$(git -C "$PWD" rev-parse --show-toplevel 2>/dev/null || true)"
  DEFAULT_PROJECT="${CURRENT_REPO:-$HOME/Documents/Projects}"
  if [[ -t 0 ]]; then
    printf 'Project folder [%s]: ' "$DEFAULT_PROJECT"
    read -r PROJECT_DIR
    PROJECT_DIR="${PROJECT_DIR:-$DEFAULT_PROJECT}"
  else
    PROJECT_DIR="$DEFAULT_PROJECT"
  fi
fi

if [[ "${1:-}" == "--" ]]; then
  shift
fi

case "$PROJECT_DIR" in
  "~") PROJECT_DIR="$HOME" ;;
  "~/"*) PROJECT_DIR="$HOME/${PROJECT_DIR#\~/}" ;;
esac

if [[ ! -d "$PROJECT_DIR" ]]; then
  printf 'Project folder does not exist: %s\n' "$PROJECT_DIR" >&2
  exit 2
fi
PROJECT_DIR="$(cd "$PROJECT_DIR" && pwd)"

OPENCODE_BIN="$(resolve_opencode_bin)"
if [[ -z "$OPENCODE_BIN" ]]; then
  printf 'OpenCode was not found in PATH.\n' >&2
  exit 3
fi
if ! command -v jq >/dev/null 2>&1; then
  printf 'jq is required to prepare the OpenCode configuration.\n' >&2
  exit 3
fi
require_opencode_version

if [[ "$INFERENCE_BACKEND" == "splash" ]]; then
  launch_splash_opencode coder "$PROJECT_DIR" "$@"
  exit $?
fi

LMS_BIN="$(resolve_lms_bin)"
if [[ -z "$LMS_BIN" ]]; then
  printf 'LM Studio CLI was not found. Open LM Studio and install its CLI integration.\n' >&2
  exit 3
fi

ACTIVE_SESSION_PIDS="$(active_opencode_session_pids)"
if [[ -n "$ACTIVE_SESSION_PIDS" ]]; then
  printf 'The dedicated local model already has an OpenCode session (PID %s).\n' \
    "$(printf '%s\n' "$ACTIVE_SESSION_PIDS" | paste -sd, -)" >&2
  printf 'Continue in that session or close it before launching another.\n' >&2
  exit 7
fi
if ! acquire_session_lock; then
  printf 'Another launcher is already starting the dedicated OpenCode session.\n' >&2
  exit 7
fi
STARTED_SERVER=0
MODEL_ACQUIRED=0
cleanup() {
  release_session_lock
  local active_sessions
  active_sessions="$(active_opencode_session_pids || true)"
  if [[ -z "$active_sessions" ]]; then
    if [[ "$MODEL_ACQUIRED" -eq 1 ]]; then
      printf '\nSession finished. Unloading model to free system memory...\n' >&2
      "$LMS_BIN" unload "$MODEL_ID" >/dev/null 2>&1 || true
    fi
    if [[ "$STARTED_SERVER" -eq 1 ]]; then
      printf 'Stopping LM Studio server...\n' >&2
      "$LMS_BIN" server stop >/dev/null 2>&1 || true
    fi
  fi
}
trap cleanup EXIT INT TERM

if ! model_is_installed; then
  printf 'The %s profile requires an exact GGUF %s MTP model: %s\n' \
    "$PROFILE_TIER" "$MODEL_QUANTIZATION" "$MODEL_VARIANT_KEY" >&2
  printf 'Run %s/install.command to download it, then launch again.\n' "$PROFILE_DIR" >&2
  exit 4
fi

if ! model_is_selected; then
  printf 'LM Studio has not selected the mapped GGUF %s MTP source.\n' "$MODEL_QUANTIZATION" >&2
  printf 'In LM Studio, open My Models, choose Qwen3.8 27B > Variants, and select %s MTP GGUF.\n' \
    "$MODEL_QUANTIZATION" >&2
  exit 4
fi

if ! server_is_ready; then
  printf 'Starting the LM Studio API server...\n'
  "$LMS_BIN" server start >/dev/null
  STARTED_SERVER=1
fi

SERVER_READY=0
for _attempt in {1..30}; do
  if server_is_ready; then
    SERVER_READY=1
    break
  fi
  sleep 1
done
if [[ "$SERVER_READY" -ne 1 ]]; then
  printf 'LM Studio did not become ready at %s within 30 seconds.\n' "$LMSTUDIO_URL" >&2
  exit 5
fi

CURRENT_CONTEXT="$(loaded_context)"
if [[ -n "$CURRENT_CONTEXT" ]] && \
  { [[ "$CURRENT_CONTEXT" != "$CONTEXT_LENGTH" ]] || ! loaded_is_required_variant; }; then
  if [[ "$(loaded_status)" != "idle" ]]; then
    printf 'The dedicated Qwen instance is active with the wrong load configuration; close its active request and launch again.\n' >&2
    exit 6
  fi
  printf 'Reloading Qwen to enforce GGUF %s, MTP, and a %s-token context...\n' \
    "$MODEL_QUANTIZATION" "$CONTEXT_LENGTH"
  "$LMS_BIN" unload "$MODEL_ID" >/dev/null
  CURRENT_CONTEXT=""
fi

if [[ -z "$CURRENT_CONTEXT" ]]; then
  printf 'Loading Qwen 3.8 27B GGUF %s with MTP and a %s-token context...\n' \
    "$MODEL_QUANTIZATION" "$CONTEXT_LENGTH"
  "$LMS_BIN" load "$MODEL_BASE_KEY" \
    --identifier "$MODEL_ID" \
    --context-length "$CONTEXT_LENGTH" \
    --gpu max \
    --parallel 1 \
    --speculative-draft-mtp \
    --yes
fi
MODEL_ACQUIRED=1

MODEL_READY=0
for _attempt in {1..30}; do
  if [[ "$(loaded_context)" == "$CONTEXT_LENGTH" ]] && loaded_is_required_variant && \
    curl -fsS "$LMSTUDIO_URL/v1/models" | grep -Fq "$MODEL_ID"; then
    MODEL_READY=1
    break
  fi
  sleep 1
done
if [[ "$MODEL_READY" -ne 1 ]]; then
  printf 'Qwen 3.8 27B GGUF %s did not become available with MTP and the required context.\n' \
    "$MODEL_QUANTIZATION" >&2
  exit 6
fi

configure_opencode_environment "coder"

printf 'Launching [Qwen The Coder] in %s with %s (%s GiB detected).\n' \
  "$PROJECT_DIR" "$MODEL_QUANTIZATION" "$DETECTED_MEMORY_GIB"
cd "$PROJECT_DIR"
"$OPENCODE_BIN" --standalone "$PROJECT_DIR" \
  "$@"
