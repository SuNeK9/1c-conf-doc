from pathlib import Path

import pytest

from onec_conf_doc.config import AppConfig
from onec_conf_doc.markdown.generator import generate_markdown, write_markdown
from onec_conf_doc.markdown.templates import format_attributes_table
from onec_conf_doc.models.metadata import Attribute
from onec_conf_doc.parser.xml_parser import parse_metadata_file
from onec_conf_doc.rag.pipeline import Pipeline
from onec_conf_doc.storage.paths import md_path_for_object

FIXTURES = Path(__file__).parent / "fixtures" / "export_minimal"


def _unescaped_pipe_count(line: str) -> int:
    count = 0
    escaped = False
    for ch in line:
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "|":
            count += 1
    return count


def test_format_attributes_table_escapes_composite_type() -> None:
    table = format_attributes_table(
        [
            Attribute(
                name="Владелец",
                type_repr="CatalogRef.Контрагенты | CatalogRef.Организации",
                synonym="Владелец",
                comment="Составной | тип",
                is_required=True,
            )
        ]
    )
    assert r"CatalogRef.Контрагенты \| CatalogRef.Организации" in table
    assert r"Составной \| тип" in table
    data_row = next(line for line in table.splitlines() if line.startswith("| Владелец"))
    assert _unescaped_pipe_count(data_row) == 6
    header = table.splitlines()[0]
    assert _unescaped_pipe_count(header) == 6


def test_generate_markdown_contains_sections(tmp_path: Path) -> None:
    path = FIXTURES / "Catalogs" / "Номенклатура.xml"
    obj = parse_metadata_file(path, "Catalog", source_root=FIXTURES)
    md = generate_markdown(obj)
    assert "# Справочник: Номенклатура" in md
    assert "## Реквизиты" in md
    assert "Артикул" in md
    assert "## Табличные части" in md


def test_generate_markdown_report_sections() -> None:
    path = FIXTURES / "Reports" / "ТестовыйОтчет.xml"
    obj = parse_metadata_file(path, "Report", source_root=FIXTURES)
    md = generate_markdown(obj)
    assert "# Отчёт: ТестовыйОтчет" in md
    assert "## Модуль объекта" in md
    assert "```bsl" in md
    assert "ПриКомпоновкеРезультата" in md
    assert "## Запрос СКД: НаборДанных1" in md
    assert "## Запрос СКД: НаборДанных2" in md
    assert "```1c" in md
    assert "Справочник.Номенклатура" in md


def test_generate_markdown_information_register() -> None:
    path = FIXTURES / "InformationRegisters" / "КадроваяИсторияСотрудников.xml"
    obj = parse_metadata_file(path, "InformationRegister", source_root=FIXTURES)
    md = generate_markdown(obj)
    assert "# Регистр сведений: КадроваяИсторияСотрудников" in md
    assert "**Периодичность:** Second" in md
    assert "**Режим записи:** RecorderSubordinate" in md
    assert "## Измерения" in md
    assert "Сотрудник" in md
    assert "ГоловнаяОрганизация" in md


def test_generate_markdown_role_rights() -> None:
    path = FIXTURES / "Roles" / "ТестоваяРоль.xml"
    obj = parse_metadata_file(path, "Role", source_root=FIXTURES)
    md = generate_markdown(obj)
    assert "# Роль: ТестоваяРоль" in md
    assert "## Права" in md
    assert "**Объектов с правами:** 3" in md
    assert "## Права: Catalog" in md
    assert "Номенклатура" in md
    assert "Read, View" in md
    assert "## Права: Document" in md
    assert "ТекущийСотрудник" in md
    assert "## Права: Configuration" in md
    assert "ThinClient" in md


def test_write_markdown_catalog(tmp_path: Path) -> None:
    path = FIXTURES / "Catalogs" / "Номенклатура.xml"
    obj = parse_metadata_file(path, "Catalog", source_root=FIXTURES)
    docs_dir = tmp_path / "docs" / "ТестоваяКонфигурация"
    expected = generate_markdown(obj, configuration_name="ТестоваяКонфигурация")
    out = write_markdown(
        obj,
        docs_dir,
        configuration_name="ТестоваяКонфигурация",
    )
    assert out.exists()
    assert out.read_text(encoding="utf-8") == expected


def test_index_pipeline_without_embeddings(tmp_path: Path) -> None:
    cfg = AppConfig(source=FIXTURES, output=tmp_path / "output")
    pipeline = Pipeline(cfg)
    stats = pipeline.index_export(skip_embeddings=True)

    assert stats.objects_total == 15
    assert stats.objects_updated == 15
    assert stats.configuration_name == "ТестоваяКонфигурация"
    docs = tmp_path / "output" / "docs" / "ТестоваяКонфигурация"
    assert (docs / "catalogs" / "Номенклатура.md").exists()
    assert (docs / "subsystems" / "Продажи" / "Розница.md").exists()
    assert (docs / "subsystems" / "Розница.md").exists()
    assert cfg.db_path.exists()

    objects = pipeline.indexer.list_objects(config_id=pipeline.active_configuration.id, limit=50)
    assert len(objects) == 15

    stats2 = pipeline.index_export(skip_embeddings=True)
    assert stats2.objects_skipped == 15
    assert stats2.objects_updated == 0
    assert stats2.chunks_rebuilt == 0

    config_id = pipeline.active_configuration.id
    chunk_ids_first = pipeline.indexer.get_chunk_ids_for_config(config_id)
    stats3 = pipeline.index_export(skip_embeddings=True)
    chunk_ids_second = pipeline.indexer.get_chunk_ids_for_config(config_id)
    assert chunk_ids_first == chunk_ids_second
    assert stats3.chunks_rebuilt == 0


def test_generate_markdown_constant_shows_value_type() -> None:
    obj = parse_metadata_file(
        FIXTURES / "Constants" / "ОсновнойСклад.xml",
        "Constant",
        source_root=FIXTURES,
    )
    md = generate_markdown(obj)
    assert "**Тип значения:** CatalogRef.Склады" in md
    assert "**Тип:** Constant" in md


def test_generate_markdown_subsystem_content_and_nested_name() -> None:
    obj = parse_metadata_file(
        FIXTURES / "Subsystems" / "Продажи" / "Subsystems" / "Розница.xml",
        "Subsystem",
        source_root=FIXTURES,
    )
    md = generate_markdown(obj)
    assert "# Подсистема: Продажи/Розница" in md
    assert "## Состав" in md
    assert "Document.РеализацияТоваров" in md
    assert "HTML-справка вложенной подсистемы" in md


def test_generate_markdown_task_chart_and_journal_sections() -> None:
    task = parse_metadata_file(
        FIXTURES / "Tasks" / "ЗадачаИсполнителя.xml",
        "Task",
        source_root=FIXTURES,
    )
    task_md = generate_markdown(task)
    assert "## Реквизиты" in task_md
    assert "## Реквизиты адресации" in task_md
    assert "Исполнитель" in task_md

    chart = parse_metadata_file(
        FIXTURES / "ChartsOfAccounts" / "Хозрасчетный.xml",
        "ChartOfAccounts",
        source_root=FIXTURES,
    )
    chart_md = generate_markdown(chart)
    assert "## Признаки учёта" in chart_md
    assert "Валютный" in chart_md
    assert "УчетПоПодразделениям" in chart_md

    journal = parse_metadata_file(
        FIXTURES / "DocumentJournals" / "ЖурналПродаж.xml",
        "DocumentJournal",
        source_root=FIXTURES,
    )
    journal_md = generate_markdown(journal)
    assert "## Графы" in journal_md
    assert "Сумма" in journal_md
    assert "## Регистрируемые документы" in journal_md
    assert "Document.РеализацияТоваров" in journal_md


def test_md_path_for_nested_subsystem_and_rejects_parent(tmp_path: Path) -> None:
    docs_dir = tmp_path / "docs" / "ТестоваяКонфигурация"
    nested = md_path_for_object(docs_dir, "Subsystem", "Продажи/Розница")
    assert nested == docs_dir / "subsystems" / "Продажи" / "Розница.md"
    with pytest.raises(ValueError, match="Unsafe"):
        md_path_for_object(docs_dir, "Subsystem", "../secret")
