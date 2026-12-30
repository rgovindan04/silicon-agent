"""Exercise configuration parsing without a simulator or a working checkout."""

from pathlib import Path

import pytest
import yaml

from scripts.fifo_config import load_config, load_smoke_config


@pytest.fixture
def config(tmp_path: Path) -> Path:
    design = tmp_path / "design"
    design.mkdir()
    (design / "rtl.sv").touch()
    (tmp_path / "shared.sv").touch()
    (design / "tb").mkdir()
    (design / "tb" / "trace.py").touch()
    path = design / "design.yaml"
    path.write_text(
        """top_module: fifo_top
sources: [../shared.sv, rtl.sv]
parameters: {DATA_WIDTH: 16, DEPTH: 3}
test_directory: tb
test_module: trace
simulator: icarus
seed: 0
timeout_seconds: 15
"""
    )
    return path


def test_configuration_is_relative_to_yaml(
    config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(config.parent.parent)
    settings = load_config(Path("design/design.yaml"))
    assert settings.top_module == "fifo_top"
    assert settings.sources == (config.parent.parent / "shared.sv", config.parent / "rtl.sv")
    assert settings.parameters == {"DATA_WIDTH": 16, "DEPTH": 3}
    assert settings.test_directory == config.parent / "tb"
    assert settings.test_module == "trace"
    assert settings.simulator == "icarus"
    assert settings.seed == 0
    assert settings.timeout_seconds == 15


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sources", []),
        ("sources", "rtl.sv"),
        ("sources", ["missing.sv"]),
        ("top_module", "-bad"),
        ("parameters", {"DATA_WIDTH": 7, "DEPTH": 4}),
        ("parameters", {"DATA_WIDTH": 8, "DEPTH": 1}),
        ("parameters", {"DEPTH": 4}),
        ("test_directory", "absent"),
        ("test_module", "missing"),
        ("simulator", "unsupported"),
        ("seed", False),
        ("timeout_seconds", 0),
    ],
)
def test_invalid_setting(config: Path, field: str, value: object) -> None:
    data = yaml.safe_load(config.read_text())
    data[field] = value
    config.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError):
        load_smoke_config(config)


@pytest.mark.parametrize("content", ["", "sources: [", "[]", "{}"])
def test_invalid_document(tmp_path: Path, content: str) -> None:
    path = tmp_path / "design.yaml"
    path.write_text(content)
    with pytest.raises(ValueError):
        load_config(path)


def test_missing_document(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="design.yaml"):
        load_config(tmp_path / "design.yaml")


@pytest.mark.parametrize("width", [1, 4, 7])
def test_narrow_width_is_legal_except_for_smoke(config: Path, width: int) -> None:
    config.write_text(config.read_text().replace("DATA_WIDTH: 16", f"DATA_WIDTH: {width}"))
    assert load_config(config).parameters["DATA_WIDTH"] == width
    with pytest.raises(ValueError, match="Smoke"):
        load_smoke_config(config)


def test_zero_width_is_invalid(config: Path) -> None:
    config.write_text(config.read_text().replace("DATA_WIDTH: 16", "DATA_WIDTH: 0"))
    with pytest.raises(ValueError):
        load_config(config)
