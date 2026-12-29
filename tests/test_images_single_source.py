"""One image, one pin: compose.yaml owns every image tag.

Dependabot only edits compose.yaml, so tags repeated in the README and in scripts went stale:
the README gave two different NATS versions, both old, and upgrade-postgres.sh restored on an
older Postgres 18 than the stack then started.
"""
import re
from pathlib import Path

import pytest
import yaml

import compose_image

ROOT = Path(__file__).resolve().parent.parent
SERVICES = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))["services"]
SCANNED = ["README.md", "docs/*.md", "scripts/*.sh", "scripts/*.py", "bootstrap/*.sh",
           "tests/integration/*.py"]
# The old side of a tested upgrade is a fixed version on purpose.
UPGRADE_SOURCES = ("postgres:16.",)


def _expected(value):
    default = re.fullmatch(r"\$\{\w+:-([^}]+)\}", value)
    return default.group(1) if default else value


@pytest.mark.parametrize("service", sorted(SERVICES))
def test_helper_agrees_with_a_yaml_parser(service):
    assert compose_image.compose_image(service) == _expected(SERVICES[service]["image"])


def test_no_image_tag_is_repeated_outside_compose():
    names = {compose_image.compose_image(s).rsplit(":", 1)[0].rsplit("/", 1)[1] for s in SERVICES}
    tag = re.compile(rf"\b(?:{'|'.join(map(re.escape, sorted(names)))}):v?\d+\.\d+")
    repeated = [f"{path.relative_to(ROOT)}: {found}"
                for pattern in SCANNED for path in sorted(ROOT.glob(pattern))
                for found in tag.findall(path.read_text(encoding="utf-8"))
                if not found.startswith(UPGRADE_SOURCES)]
    assert not repeated, (
        f"use scripts/compose_image.py, or name the image without its tag: {repeated}")


def test_environment_override_is_ignored(monkeypatch):
    monkeypatch.setenv("POSTGRES_SYNAPSE_IMAGE", "docker.io/library/postgres:16.15-bookworm")
    assert "/postgres:18." in compose_image.compose_image("postgres-synapse")


def test_unknown_service_and_alias_are_errors(tmp_path):
    broken = tmp_path / "compose.yaml"
    broken.write_text("services:\n  web:\n    image: *missing\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no image for service 'nope'"):
        compose_image.compose_image("nope", broken)
    with pytest.raises(ValueError, match="uses the YAML alias"):
        compose_image.compose_image("web", broken)


def test_synapse_and_its_bootstrap_run_the_same_image():
    """Two literals, not one YAML alias: Dependabot failed on the alias in every run."""
    assert SERVICES["synapse"]["image"] == SERVICES["synapse-bootstrap"]["image"]


def test_command_line(capsys):
    assert compose_image.main(["qdrant"]) == 0
    assert capsys.readouterr().out.strip() == SERVICES["qdrant"]["image"]
    assert compose_image.main(["nope"]) == 1
    assert "no image for service" in capsys.readouterr().err
