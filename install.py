#!/usr/bin/env python3
"""Install the Hermes-Strata provider/tools into an existing Hermes Agent home."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from strata_hermes import runtime
from strata_hermes.config import configure, hermes_home


def install_plugin(source: Path, destination: Path) -> None:
    if destination.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = destination.with_name(destination.name + f".bak-{stamp}")
        destination.rename(backup)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hermes-home", type=Path, default=hermes_home())
    parser.add_argument("--strata-bin", default=os.environ.get("STRATA_BIN", ""))
    parser.add_argument("--model", default=None, help="Strata catalog model ID (default: preserve setting or q2_0)")
    parser.add_argument("--model-path", default=None, help="Existing local GGUF file or folder; avoids a model download")
    parser.add_argument("--port", type=int, default=runtime.DEFAULT_PORT)
    parser.add_argument("--context", type=int, default=runtime.DEFAULT_CONTEXT)
    parser.add_argument("--backend", choices=("auto", "hip", "cuda", "cpu"), default="auto")
    parser.add_argument("--vision", choices=("off", "on", "cpu", "gpu"), default="off")
    parser.add_argument("--no-start", action="store_true", help="Install/configure without starting Strata now")
    parser.add_argument("--check", action="store_true", help="Run a real tool-call smoke test after startup")
    args = parser.parse_args(argv)

    home = args.hermes_home.expanduser().resolve()
    settings_path = home / "strata-hermes.json"
    previous = {}
    if settings_path.is_file():
        try:
            previous = json.loads(settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise runtime.StrataError(f"Cannot read existing {settings_path}: {exc}") from exc
    model_path = args.model_path if args.model_path is not None else previous.get("model_path", "")
    if model_path:
        model_path = str(Path(model_path).expanduser().resolve())
        if not Path(model_path).exists():
            raise runtime.StrataError(f"Model path does not exist: {model_path}")
    settings = runtime.Settings(
        strata_bin=args.strata_bin or previous.get("strata_bin", ""),
        model=args.model or previous.get("model") or runtime.DEFAULT_MODEL,
        model_path=model_path, port=args.port,
        context=args.context, backend=args.backend, vision=args.vision,
    )
    home.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(settings.public_dict(), indent=2) + "\n", encoding="utf-8")
    if os.name != "nt":
        settings_path.chmod(0o600)

    install_plugin(ROOT / "plugins" / "model-providers" / "strata", home / "plugins" / "model-providers" / "strata")
    install_plugin(ROOT / "plugins" / "hermes-strata", home / "plugins" / "hermes-strata")

    model = settings.model
    if not args.no_start:
        report = runtime.ensure_ready(settings)
        print(f"Strata runtime: {report['status']} ({report['backend']})")
        if report.get("models"):
            model = report["models"][0]
    config_path = configure(settings, model, home)
    print(f"Hermes config: {config_path}")
    print("Installed provider: Strata Local")
    print("Installed tools: strata_status, strata_models, strata_launch, strata_check_tools")
    print("Native Hermes tools and the Plugins page were not modified.")
    if args.check:
        if args.no_start:
            print("--check requires startup; run without --no-start", file=sys.stderr)
            return 2
        result = runtime.smoke_tools(settings)
        print(json.dumps(result, indent=2))
        return 0 if result.get("ok") else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
