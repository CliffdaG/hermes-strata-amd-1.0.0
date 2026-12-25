#!/usr/bin/env python3
"""Start Strata locally, configure Hermes, then launch unmodified Hermes Agent."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strata_hermes import runtime
from strata_hermes.config import configure, hermes_home


def resolve_hermes() -> list[str]:
    explicit = os.environ.get("HERMES_BIN", "")
    if explicit:
        raw = explicit.strip().strip('"')
        if Path(raw).is_file() or shutil.which(raw):
            return [raw]
        import shlex
        parts = shlex.split(explicit, posix=os.name != "nt")
        if parts and (shutil.which(parts[0]) or Path(parts[0]).is_file()):
            return parts
        raise runtime.StrataError(f"HERMES_BIN was set but not found: {explicit}")
    found = shutil.which("hermes")
    if found:
        return [found]
    repo = os.environ.get("HERMES_INSTALL_DIR")
    if repo:
        script = Path(repo) / "hermes"
        if script.is_file():
            return [sys.executable, str(script)]
    try:
        import hermes_cli.main  # noqa: F401
        return [sys.executable, "-m", "hermes_cli.main"]
    except ImportError:
        raise runtime.StrataError(
            "Hermes Agent was not found. Install Hermes first, or set HERMES_BIN / HERMES_INSTALL_DIR."
        ) from None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--doctor", action="store_true", help="Show AMD/Strata/Hermes diagnostics and exit")
    parser.add_argument("--check", action="store_true", help="Verify native function-tool calling and exit")
    parser.add_argument("--no-configure", action="store_true", help="Do not update Hermes config on this launch")
    parser.add_argument("hermes_args", nargs=argparse.REMAINDER, help="Arguments passed to Hermes after --")
    args = parser.parse_args(argv)
    settings = runtime.Settings.load()
    if args.doctor:
        print(json.dumps(runtime.doctor(settings), indent=2))
        return 0
    report = runtime.ensure_ready(settings)
    print(f"[Hermes-Strata] {report['status']}; backend={report['backend']}; models={', '.join(report.get('models') or [])}")
    if not args.no_configure:
        model = (report.get("models") or [settings.model])[0]
        path = configure(settings, model, hermes_home())
        print(f"[Hermes-Strata] Native provider configured in {path}")
    if args.check:
        result = runtime.smoke_tools(settings)
        print(json.dumps(result, indent=2))
        return 0 if result.get("ok") else 1
    hermes = resolve_hermes()
    forwarded = args.hermes_args[1:] if args.hermes_args[:1] == ["--"] else args.hermes_args
    print(f"[Hermes-Strata] Launching Hermes with its native tools and Plugins page unchanged.")
    hermes_env = dict(os.environ)
    # Hermes Desktop may bundle a different Python version. Do not let our
    # embedded runtime's import path or working directory leak into its launcher.
    for name in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "VIRTUAL_ENV", "CONDA_PREFIX"):
        hermes_env.pop(name, None)
    return subprocess.call([*hermes, *forwarded], cwd=Path.home(), env=hermes_env)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except runtime.StrataError as exc:
        print(f"[Hermes-Strata] ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
