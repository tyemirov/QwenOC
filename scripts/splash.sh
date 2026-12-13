#!/bin/bash

SPLASH_FORMULA="incoai/tap/splash"
SPLASH_URL="http://127.0.0.1:8000"
SPLASH_MODEL_MAP="$PROFILE_ROOT/configs/splash-models.json"
SPLASH_STARTUP_SECONDS=1800
SPLASH_QWEN4_VERSION=1.8.1
SPLASH_SERVER_PID=""
SPLASH_LOG_FILE=""

ensure_splash_installed() {
  if command -v splash >/dev/null 2>&1; then
    return 0
  fi
  local brew_bin
  brew_bin="$(command -v brew || true)"
  if [[ -z "$brew_bin" ]]; then
    printf 'Splash is missing. Install Homebrew from https://brew.sh, then run this command again.\n' >&2
    return 3
  fi
  printf 'Installing Splash through Homebrew...\n'
  if ! "$brew_bin" install "$SPLASH_FORMULA"; then
    printf 'Could not install Splash with Homebrew (%s). See the installation error above.\n' "$SPLASH_FORMULA" >&2
    return 3
  fi
  hash -r
  if ! command -v splash >/dev/null 2>&1; then
    printf 'Homebrew completed, but splash is not in PATH. Load the Homebrew shell environment, then run this command again.\n' >&2
    return 3
  fi
}

prepare_splash_runtime() {
  if ! splash_is_listening; then
    ensure_splash_installed || return $?
    check_splash_model_support
  fi
}

check_splash_model_support() {
  if [[ "$MODEL_FORMAT" != "gguf" ]]; then
    return 0
  fi
  local help version
  if ! help="$(splash serve --help 2>&1)" || [[ "$help" != *GGUF* ]]; then
    printf 'The installed Splash CLI cannot load the selected GGUF model: %s.\n' "$MODEL_ID" >&2
    return 3
  fi
  if ! version="$(splash --version)" || ! version_at_least "${version#Splash }" "$SPLASH_QWEN4_VERSION"; then
    printf 'Qwen4 needs Splash %s or later. Run brew upgrade %s.\n' "$SPLASH_QWEN4_VERSION" "$SPLASH_FORMULA" >&2
    return 3
  fi
}

initialize_splash_profile() {
  if [[ -n "${SPLASH_PORT+x}" ]]; then
    printf 'Splash uses port 8000. Unset SPLASH_PORT before launch.\n' >&2
    return 2
  fi
  for dependency in curl jq; do
    if ! command -v "$dependency" >/dev/null 2>&1; then
      printf 'Splash integration requires %s. Run bash "%s/install.command" --backend splash.\n' "$dependency" "$PROFILE_ROOT" >&2
      return 3
    fi
  done
  local profile name
  if ! DETECTED_MEMORY_GIB="$(physical_memory_gib)" || [[ ! "$DETECTED_MEMORY_GIB" =~ ^[0-9]+$ ]]; then
    printf 'Could not detect physical memory for the Splash model selection.\n' >&2
    return 2
  fi
  if ! profile="$(jq -er --argjson memory "$DETECTED_MEMORY_GIB" '
    map(select(.min_memory_gib <= $memory)) | max_by(.min_memory_gib) |
    select(.model | type == "string") |
    select(.max_context | type == "number") |
    select(.effort == "high" or .effort == "medium") |
    select(.coder_effort == "xhigh" or .coder_effort == .effort) |
    select(.bureaucrat_effort == "low" or .bureaucrat_effort == .effort) |
    [.model, .quantization, .format, .name, .effort, .coder_effort, .bureaucrat_effort, .max_context] | @tsv
  ' "$SPLASH_MODEL_MAP")"; then
    printf 'No Splash model profile for %s GiB. Check %s.\n' "$DETECTED_MEMORY_GIB" "$SPLASH_MODEL_MAP" >&2
    return 2
  fi
  IFS=$'\t' read -r MODEL_ID MODEL_QUANTIZATION MODEL_FORMAT name SPLASH_EFFORT SPLASH_CODER_EFFORT SPLASH_BUREAUCRAT_EFFORT SPLASH_MAX_CONTEXT <<<"$profile"
  MODEL_DISPLAY_NAME="$name Splash $MODEL_QUANTIZATION + DFlash 2"
  OPENCODE_MODEL="splash/$MODEL_ID"
  PROFILE_TIER="splash"
  # Offline diagnostics use a bounded profile; launch always reads the live limit.
  CONTEXT_LENGTH=32768
  OUTPUT_LIMIT=8192
  COMPACTION_BUFFER="$OUTPUT_LIMIT"
}

splash_api() {
  local route="$1"
  shift
  local headers=(-H "Accept: application/json")
  if [[ -n "${SPLASH_API_KEY:-}" ]]; then
    headers=(-H "Authorization: Bearer $SPLASH_API_KEY")
  fi
  curl -fsS --connect-timeout 2 --max-time 10 "${headers[@]}" "$SPLASH_URL$route" "$@"
}

splash_is_listening() {
  curl -sS --connect-timeout 1 --max-time 2 -o /dev/null "$SPLASH_URL/ready" 2>/dev/null
}

read_splash_runtime() {
  local models context
  if ! splash_api /ready | jq -e '.status == "ready"' >/dev/null; then
    printf 'The service at %s is not a ready Splash server. Check the process using this address.\n' "$SPLASH_URL" >&2
    return 5
  fi
  if ! models="$(splash_api /v1/models)" || ! jq -e --arg model "$MODEL_ID" \
    '.data | length == 1 and .[0].id == $model' <<<"$models" >/dev/null; then
    printf 'Splash at %s must serve %s. Check the model and SPLASH_API_KEY.\n' "$SPLASH_URL" "$MODEL_ID" >&2
    return 5
  fi
  if ! context="$(jq -er \
    --argjson maximum "$SPLASH_MAX_CONTEXT" '
      .data[0].context_length |
      select(type == "number") |
      select(. == floor and . >= 4096) | [., $maximum] | min
    ' <<<"$models")"; then
    printf 'Splash at %s did not report a valid ready context limit for %s.\n' "$SPLASH_URL" "$MODEL_ID" >&2
    return 5
  fi
  CONTEXT_LENGTH="$context"
  OUTPUT_LIMIT=$((CONTEXT_LENGTH / 4))
  (( OUTPUT_LIMIT <= 32768 )) || OUTPUT_LIMIT=32768
  COMPACTION_BUFFER="$OUTPUT_LIMIT"
}

splash_config_content() {
  jq -c --arg model "$MODEL_ID" --arg selection "$OPENCODE_MODEL" \
    --arg coder "$SPLASH_CODER_EFFORT" --arg bureaucrat "$SPLASH_BUREAUCRAT_EFFORT" \
    --arg effort "$SPLASH_EFFORT" --arg name "$MODEL_DISPLAY_NAME" --arg endpoint "$SPLASH_URL/v1" \
    --argjson context "$CONTEXT_LENGTH" --argjson output "$OUTPUT_LIMIT" '
    .policies = [
      {action: "provider.use", resource: "*", effect: "deny"},
      {action: "provider.use", resource: "splash", effect: "allow"}
    ] |
    .model = $selection |
    .agents |= with_entries(.value.model = ($selection + "#" + (
      if .key == "qwen-local" then $coder
      elif .key == "qwen-bureaucrat" then $bureaucrat
      else $effort end))) |
    .providers = {splash: {
      package: "@opencode/ai/providers/openai-compatible", name: "Splash",
      settings: {baseURL: $endpoint, apiKey: "{env:SPLASH_API_KEY}", timeout: 1800000},
      models: {($model): {
        modelID: $model, name: $name,
        capabilities: {tools: true, input: ["text", "image", "pdf"], output: ["text"]},
        compatibility: {reasoningField: "reasoning_content", maxTokensField: "max_tokens"},
        limit: {context: $context, input: ($context - $output), output: $output},
        body: {reasoning_effort: $effort, top_k: 20,
               temperature: .providers.lmstudio.models["qwen3.8-27b"].body.temperature,
               top_p: .providers.lmstudio.models["qwen3.8-27b"].body.top_p},
        variants: ["none", "low", $effort, "xhigh"] | map({id: ., body: {reasoning_effort: .}})
      }}
    }} |
    .compaction.buffer = $output
  '
}

stop_owned_splash() {
  if [[ -n "$SPLASH_SERVER_PID" ]]; then
    if kill -0 "$SPLASH_SERVER_PID" 2>/dev/null; then
      printf '\nStopping the Splash server started by this session...\n' >&2
      kill -TERM "$SPLASH_SERVER_PID"
    fi
    wait "$SPLASH_SERVER_PID" || : # A terminated server can return a signal status.
    SPLASH_SERVER_PID=""
  fi
  release_session_lock
}

show_splash_startup_log() {
  printf 'Splash log: %s (last 80 lines)\n' "$SPLASH_LOG_FILE" >&2
  tail -n 80 "$SPLASH_LOG_FILE" >&2
}

start_splash_session() {
  if [[ -n "$(active_opencode_session_pids)" ]] || ! acquire_session_lock; then
    printf 'The dedicated local model already has an OpenCode session.\n' >&2
    return 7
  fi
  trap stop_owned_splash EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  if splash_is_listening; then
    read_splash_runtime
    return $?
  fi
  ensure_splash_installed || return $?
  check_splash_model_support || return $?
  local log_dir="$HOME/Library/Logs/QwenOC"
  if ! mkdir -p "$log_dir" || ! SPLASH_LOG_FILE="$(mktemp "$log_dir/splash.XXXXXX")"; then
    printf 'Could not create a Splash log in %s.\n' "$log_dir" >&2
    return 5
  fi
  printf 'Starting Splash with %s (%s GiB detected). The first run downloads and prepares the model and draft.\n' \
    "$MODEL_ID" "$DETECTED_MEMORY_GIB"
  printf 'Splash log: %s\n' "$SPLASH_LOG_FILE"
  local serve_args=(serve --model "$MODEL_ID")
  if [[ "$MODEL_FORMAT" == "gguf" ]]; then
    serve_args+=(--max-context "$SPLASH_MAX_CONTEXT" --kv-format int8)
  fi
  splash "${serve_args[@]}" </dev/null >"$SPLASH_LOG_FILE" 2>&1 &
  SPLASH_SERVER_PID=$!
  local started_at="$SECONDS"
  while (( SECONDS - started_at < SPLASH_STARTUP_SECONDS )); do
    if ! kill -0 "$SPLASH_SERVER_PID" 2>/dev/null; then
      printf 'Splash stopped before readiness.\n' >&2
      show_splash_startup_log
      return 5
    fi
    if splash_api /ready 2>/dev/null | jq -e '.status == "ready"' >/dev/null; then
      if read_splash_runtime; then
        return 0
      fi
      show_splash_startup_log
      return 5
    fi
    sleep 1
  done
  printf 'Splash did not become ready within %s seconds.\n' "$SPLASH_STARTUP_SECONDS" >&2
  show_splash_startup_log
  return 5
}

launch_splash_opencode() {
  local role="$1" project="$2" agent
  shift 2
  for option in "$@"; do
    case "$option" in
      --model|--model=*|-m|-m?*|--agent|--agent=*)
        printf 'Splash mode selects its model and agent. Remove %s.\n' "$option" >&2
        return 2 ;;
    esac
  done
  start_splash_session || return $?
  configure_opencode_environment "$role" || return $?
  if [[ "$role" == "bureaucrat" ]]; then agent=qwen-bureaucrat; else agent=qwen-local; fi
  printf 'Launching %s with %s (%s-token context).\n' "$agent" "$MODEL_DISPLAY_NAME" "$CONTEXT_LENGTH"
  cd "$project" || return
  "$OPENCODE_BIN" --standalone "$project" "$@"
}
