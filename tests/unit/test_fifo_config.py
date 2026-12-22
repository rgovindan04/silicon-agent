from pathlib import Path

import yaml


def test_fifo_setup() -> None:
    design = Path(__file__).resolve().parents[2] / "designs" / "fifo"
    config = yaml.safe_load((design / "design.yaml").read_text())

    assert config["parameters"] == {"DATA_WIDTH": 8, "DEPTH": 16}
    assert config["top_module"] == "sync_fifo"
    assert (design / config["specification"]).is_file()
    assert config["sources"]
    for source in config["sources"]:
        assert (design / source).is_file()
    assert (design / config["test_directory"] / f"{config['test_module']}.py").is_file()
