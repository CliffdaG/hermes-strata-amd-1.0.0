"""One-click Windows bootstrap for the self-extracting Hermes-Strata package.

Runs with the embedded Python runtime. Installs the integration into the user's
Hermes home, verifies AMD HIP + tool calling, then launches Hermes.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
PERSISTENT = LOCAL / "HermesStrata" / "app"


def pause(message: str = "Press Enter to close.") -> None:
    try:
        input(message)
    except (EOFError, OSError):
        pass


def copy_runtime() -> Path:
    if HERE.resolve() == PERSISTENT.resolve():
        return PERSISTENT
    PERSISTENT.mkdir(parents=True, exist_ok=True)
    for source in HERE.iterdir():
        if source.is_file() and source.name not in {"bootstrap.py"}:
            shutil.copy2(source, PERSISTENT / source.name)
    for folder in ("strata_hermes", "plugins", "launchers", "docs", "yaml"):
        source = HERE / folder
        if source.is_dir():
            shutil.copytree(source, PERSISTENT / folder, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return PERSISTENT


def candidates(env_name: str, names: tuple[str, ...], extra: list[Path]) -> list[str]:
    found: list[str] = []
    explicit = os.environ.get(env_name, "")
    if explicit:
        found.append(explicit)
    for name in names:
        located = shutil.which(name)
        if located:
            found.append(located)
    found.extend(str(path) for path in extra if path.is_file())
    return list(dict.fromkeys(found))


def detect_strata() -> str:
    local = LOCAL / "Programs" / "Strata"
    extra = [
        local / "strata.exe",
        LOCAL / "Strata" / "strata.exe",
        Path.home() / "Strata" / "strata.exe",
        Path.cwd() / "strata.exe",
        HERE / "strata.exe",
    ]
    extra.extend(sorted((LOCAL / "Strata" / "engine-bundle").glob("*/strata.exe"), reverse=True))
    extra.extend(sorted((LOCAL / "Strata" / "components" / "engine").glob("*/strata.exe"), reverse=True))
    choices = candidates("STRATA_BIN", ("strata", "strata.exe"), extra)
    if not choices:
        raise RuntimeError(
            "Strata was not found. Install the AMD/HIP-capable Strata build first, "
            "then run this EXE again (or set STRATA_BIN to strata.exe)."
        )
    return choices[0]


def detect_hermes() -> str:
    extra = [
        LOCAL / "Programs" / "Hermes Agent" / "Hermes Agent.exe",
        LOCAL / "Programs" / "Hermes" / "Hermes.exe",
        LOCAL / "Programs" / "hermes" / "hermes.exe",
        Path.home() / ".local" / "bin" / "hermes.exe",
        Path.cwd() / "hermes.exe",
    ]
    choices = candidates("HERMES_BIN", ("hermes", "hermes.exe"), extra)
    if not choices:
        raise RuntimeError(
            "Hermes Agent was not found. Install Hermes Agent first, then run this EXE again "
            "(or set HERMES_BIN to the Hermes executable)."
        )
    return choices[0]


def run(command: list[str], *, env: dict[str, str] | None = None) -> int:
    print("\n> " + subprocess.list2cmdline(command), flush=True)
    return subprocess.call(command, env=env)


def main() -> int:
    print("Hermes x Strata AMD one-click setup")
    print("===================================")
    app = copy_runtime()
    strata = detect_strata()
    hermes = detect_hermes()
    print(f"Strata:  {strata}")
    print(f"Hermes:  {hermes}")

    env = dict(os.environ)
    env["STRATA_BIN"] = strata
    env["HERMES_BIN"] = hermes
    env["PYTHONPATH"] = str(app)

    install_cmd = [sys.executable, str(app / "install.py"), "--no-start"]
    if env.get("STRATA_HERMES_MODEL_PATH"):
        install_cmd.extend(["--model-path", env["STRATA_HERMES_MODEL_PATH"]])
    if env.get("STRATA_HERMES_MODEL"):
        install_cmd.extend(["--model", env["STRATA_HERMES_MODEL"]])
    if env.get("STRATA_HERMES_CONTEXT"):
        install_cmd.extend(["--context", env["STRATA_HERMES_CONTEXT"]])
    if env.get("STRATA_HERMES_BACKEND"):
        install_cmd.extend(["--backend", env["STRATA_HERMES_BACKEND"]])
    install = run(install_cmd, env=env)
    if install:
        return install
    check = run([sys.executable, str(app / "launch.py"), "--check"], env=env)
    if check:
        print("\nStrata started, but the native tool-call check did not pass.", file=sys.stderr)
        return check
    print("\nChecks passed. Launching Hermes with Strata Local...", flush=True)
    return run([sys.executable, str(app / "launch.py")], env=env)


if __name__ == "__main__":
    try:
        code = main()
    except Exception as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        code = 2
    if code:
        pause("\nSetup did not complete. Press Enter to close.")
    raise SystemExit(code)
