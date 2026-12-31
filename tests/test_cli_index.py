"""CLI tests for conf-doc index --source / --configuration."""

from __future__ import annotations

import shutil
from pathlib import Path

from typer.testing import CliRunner

from onec_conf_doc.cli import app
from onec_conf_doc.config import AppConfig, save_config
from onec_conf_doc.export_slot import ensure_export_slot
from onec_conf_doc.models.metadata import ConfigurationInfo
from onec_conf_doc.rag.pipeline import Pipeline

FIXTURES = Path(__file__).parent / "fixtures" / "export_minimal"
CONFIG_NAME = "ТестоваяКонфигурация"
OTHER_NAME = "ДругаяКонфигурация"

runner = CliRunner()


def _write_config(tmp_path: Path) -> Path:
    cfg = AppConfig(source=tmp_path / "unused-export", output=tmp_path / "output")
    path = tmp_path / "config.yaml"
    save_config(cfg, path)
    return path


def _load_cfg(tmp_path: Path) -> AppConfig:
    return AppConfig(source=tmp_path / "unused-export", output=tmp_path / "output")


def _copy_export(tmp_path: Path, name: str = "export") -> Path:
    dest = tmp_path / name
    shutil.copytree(FIXTURES, dest)
    return dest


def _rename_configuration(export: Path, new_name: str) -> None:
    config_xml = export / "Configuration.xml"
    text = config_xml.read_text(encoding="utf-8")
    config_xml.write_text(text.replace(CONFIG_NAME, new_name), encoding="utf-8")


def _invoke_index(config_path: Path, *args: str):
    return runner.invoke(
        app,
        ["index", "--config", str(config_path), "--skip-embeddings", *args],
    )


def test_index_source_detects_name_from_xml(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    export = _copy_export(tmp_path)

    result = _invoke_index(config_path, "--source", str(export))

    assert result.exit_code == 0, result.output
    assert CONFIG_NAME in result.output
    pipeline = Pipeline(_load_cfg(tmp_path))
    stored = pipeline.indexer.resolve_configuration(CONFIG_NAME)
    assert stored is not None
    assert stored.objects_count > 0


def test_index_source_updates_when_db_has_several_configurations(tmp_path: Path) -> None:
    """Issue #23: the same --source command that added a config can update it."""
    config_path = _write_config(tmp_path)
    export_a = _copy_export(tmp_path, "export-a")
    export_b = _copy_export(tmp_path, "export-b")
    _rename_configuration(export_b, OTHER_NAME)

    first = _invoke_index(config_path, "--source", str(export_a))
    assert first.exit_code == 0, first.output
    second = _invoke_index(config_path, "--source", str(export_b))
    assert second.exit_code == 0, second.output

    pipeline = Pipeline(_load_cfg(tmp_path))
    assert len(pipeline.indexer.list_configurations()) == 2

    update = _invoke_index(config_path, "--source", str(export_a))
    assert update.exit_code == 0, update.output
    assert CONFIG_NAME in update.output


def test_index_source_and_configuration_without_slot(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    export = _copy_export(tmp_path)

    result = _invoke_index(
        config_path,
        "--source",
        str(export),
        "--configuration",
        CONFIG_NAME,
    )

    assert result.exit_code == 0, result.output
    assert CONFIG_NAME in result.output
    slot = _load_cfg(tmp_path).export_dir_for(CONFIG_NAME)
    assert not slot.exists() or not any(slot.iterdir())


def test_index_source_and_configuration_mismatch(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    export = _copy_export(tmp_path)

    result = _invoke_index(
        config_path,
        "--source",
        str(export),
        "--configuration",
        OTHER_NAME,
    )

    assert result.exit_code != 0
    combined = f"{result.output}\n{result.exception}"
    assert "ожидалась" in combined


def test_index_configuration_without_source_requires_slot(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)

    result = _invoke_index(config_path, "--configuration", CONFIG_NAME)

    assert result.exit_code == 1
    assert "нет выгрузки" in result.output


def test_index_configuration_from_slot(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    cfg = _load_cfg(tmp_path)
    slot = ensure_export_slot(cfg, CONFIG_NAME)
    shutil.copytree(FIXTURES, slot, dirs_exist_ok=True)

    result = _invoke_index(config_path, "--configuration", CONFIG_NAME)

    assert result.exit_code == 0, result.output
    assert CONFIG_NAME in result.output


def test_index_without_flags_asks_configuration_when_slots_exist(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    cfg = _load_cfg(tmp_path)
    slot = ensure_export_slot(cfg, CONFIG_NAME)
    (slot / "placeholder.txt").write_text("x", encoding="utf-8")

    result = runner.invoke(app, ["index", "--config", str(config_path)])

    assert result.exit_code == 1
    assert "--configuration" in result.output
    assert CONFIG_NAME in result.output
    assert "migrate-exports" in result.output


def test_index_source_allowed_when_slots_exist(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    cfg = _load_cfg(tmp_path)
    slot = ensure_export_slot(cfg, CONFIG_NAME)
    (slot / "placeholder.txt").write_text("x", encoding="utf-8")
    export = _copy_export(tmp_path)

    result = _invoke_index(config_path, "--source", str(export))

    assert result.exit_code == 0, result.output
    assert CONFIG_NAME in result.output


def test_index_source_uses_path_not_slot(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    cfg = _load_cfg(tmp_path)
    slot = ensure_export_slot(cfg, CONFIG_NAME)
    shutil.copytree(FIXTURES, slot, dirs_exist_ok=True)
    catalog = slot / "Catalogs" / "Номенклатура.xml"
    assert catalog.is_file()
    catalog.unlink()

    export = _copy_export(tmp_path)
    result = _invoke_index(
        config_path,
        "--source",
        str(export),
        "--configuration",
        CONFIG_NAME,
    )

    assert result.exit_code == 0, result.output
    pipeline = Pipeline(_load_cfg(tmp_path))
    stored = pipeline.indexer.resolve_configuration(CONFIG_NAME)
    assert stored is not None
    objects = pipeline.indexer.list_objects(config_id=stored.id)
    names = {obj.name for obj in objects}
    assert "Номенклатура" in names


def test_index_source_with_dummy_second_configuration(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path)
    export = _copy_export(tmp_path)
    first = _invoke_index(config_path, "--source", str(export))
    assert first.exit_code == 0, first.output

    pipeline = Pipeline(_load_cfg(tmp_path))
    pipeline.indexer.upsert_configuration(ConfigurationInfo(name=OTHER_NAME, synonym=""))
    assert len(pipeline.indexer.list_configurations()) == 2

    update = _invoke_index(config_path, "--source", str(export))
    assert update.exit_code == 0, update.output
