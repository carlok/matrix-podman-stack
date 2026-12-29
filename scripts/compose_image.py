#!/usr/bin/env python3
"""Print the image that compose.yaml pins for a service.

Scripts that run an image outside Compose call this instead of repeating the tag, so
compose.yaml stays the only file that Dependabot has to update. For an image written as
`${VAR:-default}` it prints the default: the environment may still name an older image.

Standard library only, because upgrade-postgres.sh runs before any pip install.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

COMPOSE_FILE = Path(__file__).resolve().parents[1] / "compose.yaml"


def compose_image(service: str, compose_file: Path = COMPOSE_FILE) -> str:
    text = compose_file.read_text(encoding="utf-8")
    block = re.search(rf"^  {re.escape(service)}:\n((?:(?:    .*)?\n)+)", text, re.MULTILINE)
    image = re.search(r"^    image:\s*(\S+)", block.group(1), re.MULTILINE) if block else None
    if image is None:
        raise ValueError(f"no image for service {service!r} in {compose_file}")
    value = image.group(1)
    if value.startswith("*"):
        anchor = re.search(rf"&{re.escape(value[1:])}\s+(\S+)", text)
        if anchor is None:
            raise ValueError(f"unknown YAML alias {value} in {compose_file}")
        value = anchor.group(1)
    default = re.fullmatch(r"\$\{\w+:-([^}]+)\}", value)
    return default.group(1) if default else value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the image compose.yaml pins for a service.")
    parser.add_argument("service")
    args = parser.parse_args(argv)
    try:
        print(compose_image(args.service))
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
