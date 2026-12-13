"""Export the LR7 application's OpenAPI without starting HTTP or model lifespan."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_APP = "mlops_project.students.serve:app"
DEFAULT_OUTPUT = "reports/openapi/lr7-openapi.json"


def export_openapi(target: str, output: Path) -> dict[str, Any]:
    """Import an ASGI app object and serialize its generated schema, not a fixture."""
    module_name, separator, attribute = target.partition(":")
    if not separator or not module_name or not attribute:
        raise ValueError("Application must be specified as module:attribute")
    module = importlib.import_module(module_name)
    app = getattr(module, attribute, None)
    if not callable(getattr(app, "openapi", None)):
        raise TypeError(f"{target} must expose an app with an openapi() method")

    schema = app.openapi()
    if not isinstance(schema, dict) or not isinstance(schema.get("info"), dict):
        raise TypeError("Application did not return an OpenAPI document with info")
    if not schema.get("openapi") or not isinstance(schema.get("paths"), dict):
        raise ValueError("OpenAPI document must contain openapi and paths")
    if schema["info"].get("version") != "0.3.0":
        raise ValueError("LR7 requires info.version=0.3.0")

    # Validate serialization before touching any existing evidence file.
    content = json.dumps(schema, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
    return schema


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", default=DEFAULT_APP, help="Import target module:attribute")
    parser.add_argument("--output", type=Path, default=Path(DEFAULT_OUTPUT))
    args = parser.parse_args(argv)
    try:
        schema = export_openapi(args.app, args.output)
    except (ImportError, OSError, TypeError, ValueError) as exc:
        print(f"OpenAPI export failed: {exc}", file=sys.stderr)
        return 1
    print(f"OpenAPI {schema['info']['version']} exported to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
