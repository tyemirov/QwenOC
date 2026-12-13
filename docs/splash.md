# Splash inference

QwenOC selects Splash on an Apple M3 or newer with at least 64 GiB of unified memory and macOS 26.4 or later.
The [model map](../configs/splash-models.json) sets the model and context limit.

| Unified memory | Splash model | Maximum context | Coder | Bureaucrat |
| --- | --- | ---: | --- | --- |
| 64 GiB or more | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K` | 131,072 | `xhigh` | `high` |
| 36 to 63 GiB with `--backend splash` | `incoai/Qwen3.8-27B-Splash` | 262,144 | `medium` | `low` |

## Install and start

Use [Splash 1.8.1](https://github.com/incoai/splash/releases/tag/1.8.1) and [OpenCode 2.5.1](https://github.com/anomalyco/opencode/releases/tag/v2.5.1).
The installer uses Homebrew to install missing tools. To update existing installations, run this command.

```bash
brew upgrade incoai/tap/splash anomalyco/tap/opencode-v2
```

Run the installer once. Then start the agent for your project.

```bash
bash install.command --backend splash
bash launch-coder.command --backend splash ~/Development/my-project
bash launch-bureaucrat.command --backend splash ~/Documents/OfficeWorkspace
```

The Qwen4 download includes 50.9 GB of weights, a vision file and a DFlash 2 draft.
Allow space for the runtime cache. Splash uses INT8 for the KV cache.
The Bureaucrat requires [Google and Chrome setup](bureaucrat-setup.md).

## Runtime behavior

If Splash is missing, the launcher installs it through Homebrew.
Bureaucrat completes this check before Google setup.

The launcher starts Splash if the selected port has no HTTP server.
The first startup can take up to 30 minutes for the download and initialization.
The launcher writes Splash output to a separate file in `~/Library/Logs/QwenOC/`.
It prints the log path before startup and keeps the file after the session.
Splash output cannot interrupt the OpenCode display.
If startup fails, the last 80 log lines appear in the terminal.
The launcher checks readiness, the exact model ID, and the reported context limit before it starts OpenCode.
If an existing server has the wrong model or credentials, the launcher stops with an error.

QwenOC uses the smaller of the server context and the limit in the model map.
At 131,072 tokens, the input limit is 98,304 tokens. The output limit and the compaction reserve are each 32,768 tokens.
For smaller contexts, QwenOC reserves one quarter of the context for output.

Qwen4 accepts `none`, `low`, `high` and `xhigh` through Splash. The title and compaction agents use `high` for Qwen4.
Both agents use `top_k=20` and the Chat Completions API.

The launchers share a session lock. When OpenCode exits, the launcher stops only the server that it started.

## Port, authentication, and cache

The endpoint is `http://127.0.0.1:8000/v1`.
QwenOC uses port 8000 for both Splash model profiles.
New Splash builds have port options, but QwenOC keeps this endpoint fixed.
If you previously set `SPLASH_PORT`, remove it with `unset SPLASH_PORT` before launch.
If another service uses port 8000, stop that service before launch.
QwenOC reports the conflict and does not stop that service.

To use authentication, set `SPLASH_API_KEY` in the shell before setup or launch.
An existing server and the launcher must use the same key.
QwenOC references the environment variable in its OpenCode configuration.
It does not save the key in repository configuration files.

Splash owns its downloads and model cache.
Set `HF_HUB_CACHE` before the first run to select another cache directory.

## Diagnostics and validation

Run the read-only configuration check:

```bash
bash doctor.command --backend splash
```

If Splash is stopped, this command reports the skipped live check.
To require an active server, use:

```bash
bash doctor.command --backend splash --require-live ~/Development/my-project
```

The doctor checks the model ID, the context limit and both agent profiles.
With `--require-live`, it also checks the Context7 and `gh_grep` connections in one temporary OpenCode session.
It does not send an inference request. The Bureaucrat launcher checks Google authorization and Chrome before the session starts.

## Previous Q4 coding test

On December 13, 2026, the Coder corrected a Python function that merges overlapping intervals.
It read the source and tests, changed the function and ran the tests.
The tests failed before the change and passed after it.

The Mac used an M5 Pro with 64 GiB of unified memory, Splash 1.8.1 and OpenCode 2.5.1.
With `UD-Q4_K_M`, Splash reported a 131,072-token context, INT8 KV cache and `high` reasoning effort.

The eight requests with tools generated 1,828 tokens at approximately 140 tokens per second.
This rate divides the output tokens by the sum of the generation times.
It excludes prompt processing, tool execution and the separate request without tools.
The test used one task. It does not measure a speed difference from Qwen 3.8.

## Q6 checks on the same Mac

The OpenCode terminal showed `xhigh` for the Coder and `high` for the Bureaucrat.
Splash reported these settings for the requests with tools.
The Bureaucrat put three sample invoices in the correct order by due date.
The Coder corrected the same Python function and ran the tests successfully.

The five Coder requests with tools generated 1,304 tokens at approximately 135 tokens per second.
Splash reported memory pressure during the test. macOS reported zero swap use after the test.

The server reported a 131,072-token context. The largest request used 18,763 input tokens.
These checks verify the settings and the two tasks. They do not establish a difference in quality between Q4 and Q6.
