# Hermes × Strata — native local models, AMD-ready

This package integrates **Strata** into **Hermes Agent** through Hermes's own extension APIs. It does not fork or replace Hermes's UI, plugin manager, tool registry, gateway, memory, browser, terminal, or model transport.

The result:

- **Strata Local** appears as a first-class Hermes model provider.
- The local API endpoint, model ID, context length and placeholder local credential are configured automatically.
- Hermes starts and health-checks the configured Strata model when needed.
- On an AMD Radeon GPU, the launcher selects **HIP**, verifies that a usable HIP engine exists, and refuses to silently use a CUDA-only build.
- Hermes's native tools continue to use the normal OpenAI-compatible tool-calling path.
- The **Plugins page remains Hermes's own page**. An additive `hermes-strata` plugin appears there with four Strata tools.
- No cloud fallback is configured for the main or auxiliary model.

> **Hardware target:** i7-8700K + Radeon RX 7800 XT 16 GB. The integration delegates GPU inference to Strata's HIP backend; it does not implement a second inference engine.

## What is included

```text
install.py                         Installer and config merger
launch.py                          Managed Strata → Hermes launcher
strata_hermes/
  runtime.py                       Loopback server, AMD detection, HIP verification
  config.py                        Backup-preserving Hermes config merger
plugins/
  model-providers/strata/          Native Hermes provider profile
  hermes-strata/                   Additive Strata tools for the Plugins page
launchers/
  Hermes-Strata.cmd                 Windows launcher
  hermes-strata.sh                  Linux/macOS launcher
tests/                             Integration and compatibility tests
docs/ARCHITECTURE.md               Design and trust boundaries
docs/VERIFICATION.md               Test evidence and remaining hardware validation
```

## Requirements

1. An existing **Hermes Agent** installation.
2. A Strata build that includes the **AMD HIP engine** for your GPU.
   - RX 7800 XT is `gfx1101`.
   - Use Strata's RDNA3/HIP package on Windows or RX7000/HIP support on Linux.
   - **Do not use the CUDA-only `v0.3.0` executable archive** reviewed earlier.
3. Python 3.10+ in the same environment as Hermes, with PyYAML available.
4. Enough memory for the selected model. 64 GB system RAM is recommended; 32 GB requires a smaller model and more CPU/GPU offloading.

## One-click Windows EXE

If you do not want to use a terminal, run:

```text
Hermes-Strata-AMD-Setup-1.0.0.exe
```

The EXE contains its own embedded Python 3.12 runtime and PyYAML, so system Python is not required. It installs the integration under `%LOCALAPPDATA%\HermesStrata`, locates Strata and Hermes, verifies AMD HIP and native tool calling, then launches Hermes.

Prerequisites remain:

- Hermes Agent is installed.
- An AMD/HIP-capable Strata build is installed.
- If automatic detection cannot find either program, set `STRATA_BIN` or `HERMES_BIN` to its full executable path before running the EXE.

The EXE is not code-signed, so Windows SmartScreen may warn. It does not download Hermes, Strata, GPU drivers, or models.

## Manual install

### Windows — i7-8700K + RX 7800 XT

Extract this package. Open Command Prompt in its folder:

```bat
py -3 install.py --strata-bin "C:\path\to\Strata\strata.exe" --model q2_0 --context 65536 --backend hip --check
```

Then start Hermes through the managed launcher:

```bat
launchers\Hermes-Strata.cmd
```

You can pass normal Hermes arguments after `--`, for example:

```bat
launchers\Hermes-Strata.cmd -- --version
launchers\Hermes-Strata.cmd -- chat
```

### Linux — RX 7800 XT

```bash
chmod +x install.py launch.py launchers/hermes-strata.sh
./install.py --strata-bin /path/to/Strata/strata --model q2_0 --context 65536 --backend hip --check
./launchers/hermes-strata.sh
```

If `strata` is already on `PATH`, omit `--strata-bin`.

### Use model files you already have

Pass a local GGUF file or its containing folder instead of a catalog model ID:

```bat
py -3 install.py --strata-bin "C:\path\to\Strata\strata.exe" --model-path "D:\Models\MyModel" --context 65536 --backend hip --check
```

The setting is preserved when you rerun the installer or one-click EXE. Strata receives `--model-path`, so it does not download the default 66.4 GB `q2_0` model.

## No manual endpoint setup

The installer writes a private `strata-hermes.json` settings file and merges only Strata-owned keys into Hermes's `config.yaml`. It creates a timestamped backup before changing an existing config.

The managed endpoint is:

```text
http://127.0.0.1:18501/v1
```

It is loopback-only. `local-strata` is a non-secret placeholder for clients that require a nonempty API-key field; Strata's local-only server does not require authentication. Do not expose this server to LAN or the internet without adding a real API key.

## Native tools and plugins

Hermes's existing tools are not patched or replaced. They remain in their original toolsets and continue through Hermes's normal tool-calling pipeline.

The additive `hermes-strata` plugin provides:

| Tool | Purpose |
|---|---|
| `strata_status` | GPU vendor, selected backend, HIP/CUDA engine health, server and models |
| `strata_models` | List model IDs served by Strata |
| `strata_launch` | Start the configured model, optionally selecting a safe model name/context |
| `strata_check_tools` | Send a real function call and verify the model returns `tool_calls` |

The provider profile is under Hermes's `model-providers/` extension point, which Hermes intentionally hides from the general Plugins page. It appears in Hermes's model/provider selection instead. The tools plugin appears normally on the Plugins page.

## Useful commands

```bash
# Diagnostics only
python launch.py --doctor

# Start Strata, update Hermes config, verify tool calling, then exit
python launch.py --check

# Install without starting a model yet
python install.py --no-start

# Stop the model started by Strata
strata launch --stop
```

Environment overrides are available for advanced setups:

```text
STRATA_BIN
STRATA_HERMES_MODEL
STRATA_HERMES_PORT
STRATA_HERMES_CONTEXT
STRATA_HERMES_BACKEND=auto|hip|cuda|cpu
STRATA_HERMES_VISION=off|on|cpu|gpu
HERMES_BIN
HERMES_INSTALL_DIR
HERMES_HOME
```

## Updating

Re-run `install.py`. It replaces only its two owned plugin directories, backs up the previous plugin directories, and creates a fresh Hermes config backup. Other plugins and providers are preserved.

## Uninstall

1. Stop Strata with `strata launch --stop`.
2. Remove `~/.hermes/plugins/model-providers/strata/`.
3. Remove `~/.hermes/plugins/hermes-strata/`.
4. Restore the newest `~/.hermes/config.yaml.bak-hermes-strata-*`.
5. Remove `~/.hermes/strata-hermes.json` if no longer needed.

## Validation status

The package has automated tests for config preservation, actual Hermes provider registration, AMD→HIP selection, rejection of a CUDA-only engine, loopback model discovery, and function-tool call shape. See `docs/VERIFICATION.md`.

**Real RX 7800 XT inference and the full Hermes Desktop UI still need validation on the target machine.** The sandbox used for development has no AMD GPU or Strata runtime, so this package does not claim a completed hardware benchmark.
