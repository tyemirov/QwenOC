# QwenOC

![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-blue)
![Platform: Apple Silicon](https://img.shields.io/badge/platform-Apple%20Silicon-orange)

QwenOC runs OpenCode on your Mac. [Splash](docs/splash.md) loads Qwen4 35B A3B (`UD-Q6_K`) directly and serves it to OpenCode through a local API.

QwenOC selects this profile on an Apple M3 or newer with at least 64 GiB of unified memory and macOS 26.4 or later.
Other supported Macs use the [Qwen 3.8 profile](docs/why.md).

The Coder uses Context7 and `gh_grep` for documentation and source code. The model runs locally.

## First steps

Get the repository and start `install.command`:

```bash
git clone https://github.com/tyemirov/QwenOC.git
cd QwenOC
./install.command
```

The installer selects the model, starts the server, verifies both agent profiles and installs the terminal commands.

| Command | What opens |
| --- | --- |
| `qwen-coder` | Qwen The Coder in the current directory |
| `qwen-bureaucrat` | Qwen The Bureaucrat in `~/Documents/OfficeWorkspace` |
| `qwen-oc` | The same profile and directory as `qwen-coder` |
| `opencode` | The standard OpenCode CLI with its own settings |

## Contents

- [Necessary items](#necessary-items)
- [Install](#install)
- [Start the agents](#start-the-agents)
  - [Qwen The Coder](#qwen-the-coder)
  - [Qwen The Bureaucrat](#qwen-the-bureaucrat)
- [Verify the installation](#verify-the-installation)
- [Agent controls](#agent-controls)
- [Simplified Technical English](#simplified-technical-english)
- [Runtime limits](#runtime-limits)
- [Adjustments and network](#adjustments-and-network)
- [Security](#security)
- [Repository contents](#repository-contents)
- [Licensing](#licensing)
- [Splash setup and diagnostics](docs/splash.md)
- [Qwen 3.8 setup and diagnostics](docs/why.md)

## Necessary items

- An Apple Silicon Mac
- 32 GiB or more of unified memory. 48 GiB and 64 GiB select the next tier.
- Space for the model files and the runtime cache. See the requirements for the selected model.
- [Homebrew](https://brew.sh/)
- Internet access during the install, Google authorization, and MCP use

## Install

For a new installation, follow the [first steps](#first-steps).
If you already have QwenOC, run this command from the repository to install only the shortcuts.

```bash
./install.command --launchers-only
```

The shortcuts in `~/.local/bin` link to this repository. Keep the repository in place.
If the shell cannot find the commands, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.zshrc` and open a new terminal.
The installer preserves existing commands. If a name is in use, it reports the path and stops.

On the first start, Splash downloads approximately 53 GB for the Qwen4 weights, vision file and DFlash 2 draft.
Splash reuses these files on subsequent starts.

To select the [Qwen 3.8 profile](docs/why.md), use `--backend local` with the installer, launcher and doctor.

## Start the agents

Both launchers start Splash with `splash serve` if the Qwen4 profile is active and the server is stopped.
If a server is already active, the launcher verifies the model and context limit before it starts OpenCode.
When OpenCode exits, the launcher stops only the server it started. The model files stay on disk.

### Qwen The Coder

Run `qwen-coder` in a project directory or supply the path.

```bash
qwen-coder ~/Development/my-project
```

- Works on coding, repository work, LSP, and automatic tests.
- Includes Context7 and `gh_grep` for documentation and open-code examples.
- `launch-opencode.command` uses this launcher.

### Qwen The Bureaucrat

Run `qwen-bureaucrat` for the default workspace or supply a different path.

```bash
qwen-bureaucrat ~/Documents/OfficeWorkspace
```

- Works on Gmail, Google Drive, and Google Sheets.
- The agent makes drafts. It sends an email or removes a record only after a person check.
- The profile uses the `gmail.modify` scope for Gmail. The Drive MCP uses the `drive`, `documents`, and `spreadsheets` scopes, plus `openid` and `userinfo.email`. It uses these scopes to label the accounts. It does not use the Gmail adjustments, Google Slides, or Calendar access.
- The Chrome tools use the open Chrome Stable session. The agent can read the session data and use the accounts in the session.

Do the Chrome session and Google Workspace authorization before the first start. See [Bureaucrat install](docs/bureaucrat-setup.md).

## Verify the installation

Start the diagnostics for this profile:

```bash
./doctor.command
```

Start the diagnostics against the adjustments in a selected project:

```bash
./doctor.command ~/Development/my-project
```

The doctor checks the selected model and both agent profiles. If the server is stopped, the doctor skips the live checks.

To verify the active server and the Coder MCP connections, run this command.

```bash
./doctor.command --require-live ~/Development/my-project
```

For additional checks with Qwen 3.8, see the [profile guide](docs/why.md).

The launcher also gives the same check:

```bash
./launch-opencode.command --doctor ~/Development/my-project
```

## Agent controls

- `qwen-local` is the primary agent.
- Use `Ctrl+T` to change the reasoning effort. With Qwen4 `UD-Q6_K`, the Coder starts at `xhigh` and the Bureaucrat starts at `high`.

- Start `/finish` to continue a task until it obeys its acceptance criteria and tests.
- Start `/verify` for the last repository changes and a test check.
- Automatic compaction uses `compaction.buffer` with a limit of 32,768 tokens for the full Qwen4 context.
- The provider uses one 30-min request limit. It does not set a short SSE limit for a long request.

The model request sets the generation. The source code in `plugins/coder/` adds the task, the test results, the open failures, and the next step to the compaction context.

## Simplified Technical English

Use `/ste` to correct selected changed Markdown files through the native `ste_assist` tool.
Install both `ste-writing` and `mprlab-governor` through the Smith skill installer.

The Coder host prepares the reference before Markdown edits when the repository policy requires STE.
After each edit, it runs bounded correction attempts with the selected model.
Each request contains one prose block, specific findings, and relevant reference excerpts.
The host preserves protected literals and returns meaning changes as unapplied proposals.
Review these proposals against their source before correction.

The shared review and lookup commands inspect source without edits.
The assist command can apply accepted corrections.
A mechanical pass leaves the remaining language review to the producing agent.

```bash
make docs
make docs MPRLAB_GOVERNOR_SKILL=/path/to/mprlab-governor
```

The default skill path is under the global OpenCode configuration directory.
The `docs` target examines changed prose relative to `HEAD`, including new Markdown files.
The `ci` target includes this check.
For a complete document review, use the shared command with explicit file paths.

## Runtime limits

The launchers use one session lock for both servers.

If OpenCode reports `SSE read timed out`, close the open profile session and start it again through `launch-opencode.command`. The doctor reports more than one open profile session as a failure.

The profile does not load skills from `.claude/skills`. A skill in `.agents/skills` or the `.opencode/skills` location of this profile loads one time only.

## Adjustments and network

OpenCode reads adjustments from the launcher, the Mac, and the project. The launcher adjustments override the Mac and project adjustments. Each launcher uses `--standalone` with the selected model and agent in `OPENCODE_CONFIG_CONTENT`. The doctor reads the v2 source data and verifies the model, agent, compaction limit, and MCP adjustments. An organization config can override all the other adjustments.

OpenCode sends model requests to the Splash API at `http://127.0.0.1:8000/v1`.

## Security

QwenOC keeps inference on the Mac. OpenCode keeps sessions local.

Context7 and `gh_grep` make network requests when used. The Bureaucrat connects to Google with the scopes in the contract. See [Bureaucrat install](docs/bureaucrat-setup.md) for the scope contract.

The launcher uses the open Chrome session for the Bureaucrat. That session gives the agent access to its data, local storage, and the accounts in the session. Use this only for an agent that you control.

Send security reports to [support@mprlab.com](mailto:support@mprlab.com). Do not open an issue for a security problem. See [SECURITY.md](SECURITY.md) for the report steps.

## Repository contents

```text
install.command                 One-time idempotent setup
launch-coder.command            Launcher for Qwen The Coder (primary coding agent)
launch-bureaucrat.command       Launcher for Qwen The Bureaucrat (Gmail, Drive, Sheets)
launch-opencode.command         Alias for launch-coder.command (including cleanup)
doctor.command                  Non-destructive configuration audit
scripts/profile.sh              Canonical model and runtime contract
scripts/splash.sh               Splash startup and shutdown
configs/splash-models.json       Splash models, context limits and reasoning effort
configs/model-tiers.tsv          Qwen 3.8 memory tiers
configs/coder.jsonc              Dedicated OpenCode configuration for The Coder
configs/bureaucrat.jsonc         Dedicated OpenCode configuration for The Bureaucrat
opencode.jsonc                  Base OpenCode settings
prompts/qwen-local.txt          Qwen-specific coding-agent system prompt
prompts/qwen-bureaucrat.txt     Qwen-specific office and administrative system prompt
.opencode-coder/                Coder commands and skills
.opencode-bureaucrat/           Bureaucrat commands and skills
plugins/coder/                  Native v2 Coder source code
plugins/bureaucrat/             Native v2 Bureaucrat source code
```

## Licensing

The license for the code and adjustments in this repository is the [PolyForm Noncommercial License 1.0.0](LICENSE). Commercial use is not in the license. For commercial use, contact legal@mprlab.com. See [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md).

Splash gets [Qwen4](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) and the [DFlash 2 draft](https://huggingface.co/incoai/Qwen4-35B-A3B-DFlash2).

See the [Qwen 3.8 model license](docs/why.md#model-source-and-license) for the other profile.

QwenOC is an independent project. The third-party tools and models retain their own licenses.

For contributions, see [CONTRIBUTING.md](CONTRIBUTING.md) and [CONTRIBUTOR_LICENSE.md](CONTRIBUTOR_LICENSE.md).
