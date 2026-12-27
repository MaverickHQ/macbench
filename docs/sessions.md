# Interactive coding with oMLX

Use one command to choose a client, model and working directory. This runs a normal interactive coding session. MacBench hands over the terminal and does not start a worker, create a campaign, grade your work or enforce a time limit.

## Install once

Use Python 3.9 or later. From the checkout, run `./bin/macbench --help` or follow the [virtual environment installation](../README.md#quick-start). In a new terminal, activate the environment again with `. /path/to/macbench/.venv/bin/activate`.

For a persistent shortcut to the checkout, run these commands from the repository root on macOS. Choose this option if you want local Git updates to take effect immediately.

```sh
mkdir -p "$HOME/.local/bin"
ln -s "$PWD/bin/macbench" "$HOME/.local/bin/macbench"
export PATH="$HOME/.local/bin:$PATH"
command -v macbench
macbench --version
```

If the link already exists, inspect it with `ls -l "$HOME/.local/bin/macbench"` before changing anything. To keep the PATH setting for future zsh sessions, add the export line once to `~/.zshrc`. The link depends on this checkout staying in place.

## Choose a client and model

Install the client you intend to use and make its executable available on PATH. The adapters target the command formats of Claude Code 2.1.358, Codex CLI 0.180.0 and OpenCode 2.6.6. OpenCode needs the v2 standalone interface. Use `command -v claude`, `command -v codex` or `command -v opencode` to check your shell.

| Alias | Exact oMLX model ID |
| --- | --- |
| `glm` | `GLM-4.7-Flash-4bit` |
| `glimmer` | `Muse-Glimmer-1.5-30B-MLX-4bit` |
| `cascade` | `Nemotron-Labs-Cascade-3-30B-A3B-MLX-4bit` |

An exact model ID from the oMLX listing also works. Alias matching ignores case. Exact IDs preserve case. Before using a model, review its source, licence and memory requirements, then install it separately in oMLX.

## Preview, check and start

1. In a terminal, change to a trusted project. Preview the resolved model and folder. This works without a client installation, oMLX or a network connection.

   ```sh
   macbench claude glimmer . --offline
   ```

2. Start oMLX on loopback. Configure a local API key, disable model fallback and confirm the model is registered. MacBench reads the server port and key from `~/.omlx/settings.json`. The launcher targets the local settings format used by oMLX 0.8.8.

   ```sh
   macbench claude glimmer . --check
   ```

   This looks up the client executable and requests `GET /v1/models` from 127.0.0.1. A match confirms registration. It cannot establish that the model fits in memory or handles every client tool.

3. Start one session. The commands below are alternatives. Replace the example folder with a project you own.

   ```sh
   macbench claude glimmer .
   macbench codex cascade "$HOME/Projects/My App"
   macbench opencode glimmer .
   macbench claude --model Muse-Glimmer-1.5-30B-MLX-4bit .
   ```

   `macbench --model glimmer .` is shorthand for Claude Code. Omitting the directory selects the current folder. Confirm the printed path before giving the client a task. Interactive mode can cause oMLX to load the model. Quit the client when finished and unload the model in oMLX if you need to reclaim memory.

## What each client receives

| Client | Inference route | Local behaviour |
| --- | --- | --- |
| Claude Code | Anthropic-compatible Messages | Bare mode, manual permissions, explicit file and shell tools, strict MCP configuration. Bare mode skips automatic CLAUDE.md discovery. |
| Codex | OpenAI-compatible Responses | A dedicated Codex home per model, workspace writes, on-request approvals and web search disabled. |
| OpenCode | OpenAI-compatible Chat Completions | A standalone session with a dedicated configuration and data directories per model. |

The launcher passes the local key in the client environment and keeps it out of arguments and generated configuration files. Codex and OpenCode state lives under `~/.macbench/clients/`, separate from the campaign journal. Treat client state and session history as private. The launcher does not change your shell’s credentials or oMLX settings.

**Use trusted projects.** Clients can read project data, edit files and run shell tools. Their own configuration, logging and network behaviour still apply. Local inference alone does not isolate the project or block network access. See [security and privacy](../.github/SECURITY.md).

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Command missing or unexpected version | Run `type -a macbench` and compare with `./bin/macbench --version` from the checkout. Reinstall the wheel after upgrading the source. |
| Missing client | Put the requested executable on PATH. The preview works without one. |
| HTTP 401 or connection error | Verify the oMLX port, local key and running server. Avoid posting your settings file. |
| Model missing | Copy the exact identifier from oMLX. A download folder may use a different name. |
| Context or memory rejection | Reduce the task size, start a fresh session or free memory. The launcher leaves context and memory guard settings unchanged. |
| A campaign shows HOLD | Campaign eligibility and interactive sessions are separate. The benchmark [CLI guide](cli.md) explains the checks. |

[Back to overview](../README.md)
