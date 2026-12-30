"""Load the settings used by the FIFO simulations."""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class FifoConfig:
    top_module: str
    sources: tuple[Path, ...]
    parameters: dict[str, int]
    test_directory: Path
    test_module: str
    simulator: str
    seed: int
    timeout_seconds: int


def _integer(value: object, name: str, minimum: int) -> int:
    # YAML booleans are Python int subclasses but are invalid numeric settings.
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def load_config(path: Path) -> FifoConfig:
    """Validate FIFO inputs and resolve paths relative to the YAML file."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot load {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected a YAML mapping in {path}")

    def resolve(value: object, field: str) -> Path:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} requires a nonempty path")
        return (path.parent / value).resolve()

    top = data.get("top_module")
    if not isinstance(top, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*", top):
        raise ValueError("Invalid top_module")
    if data.get("simulator") != "icarus":
        raise ValueError("Only simulator: icarus is supported")

    files = data.get("sources")
    if not isinstance(files, list) or not files:
        raise ValueError("sources must be a nonempty list")
    sources = tuple(resolve(item, "sources") for item in files)
    for source in sources:
        if not source.is_file():
            raise ValueError(f"Missing RTL source: {source}")

    directory = resolve(data.get("test_directory"), "test_directory")
    module = data.get("test_module")
    if not isinstance(module, str) or not module.isidentifier():
        raise ValueError("Invalid test_module")
    if not (directory / f"{module}.py").is_file():
        raise ValueError(f"Missing test_module {module}.py in test_directory {directory}")

    params = data.get("parameters")
    if not isinstance(params, dict) or set(params) != {"DATA_WIDTH", "DEPTH"}:
        raise ValueError("FIFO parameters must contain exactly DATA_WIDTH and DEPTH")
    parameters = {
        "DATA_WIDTH": _integer(params["DATA_WIDTH"], "DATA_WIDTH", 1),
        "DEPTH": _integer(params["DEPTH"], "DEPTH", 2),
    }
    return FifoConfig(
        top_module=top,
        sources=sources,
        parameters=parameters,
        test_directory=directory,
        test_module=module,
        simulator=data["simulator"],
        seed=_integer(data.get("seed"), "seed", 0),
        timeout_seconds=_integer(data.get("timeout_seconds"), "timeout_seconds", 1),
    )


def load_smoke_config(path: Path) -> FifoConfig:
    """The five-cycle trace carries both 0xA5 and 0x3C without truncation."""
    cfg = load_config(path)
    if cfg.parameters["DATA_WIDTH"] < 8:
        raise ValueError("Smoke requires DATA_WIDTH >= 8")
    return cfg
