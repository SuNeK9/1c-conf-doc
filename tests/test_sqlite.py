from pathlib import Path

import pytest

from onec_conf_doc.models.metadata import ConfigurationInfo, MetadataObject
from onec_conf_doc.parser.xml_parser import parse_metadata_file
from onec_conf_doc.storage.sqlite import SQLiteIndexer

FIXTURES = Path(__file__).parent / "fixtures" / "export_minimal"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("контрагенты", ["Контрагенты"]),
        ("Контрагенты", ["Контрагенты"]),
        ("рагент", ["Контрагенты"]),
        ("ПОСТАВЩИК", ["Контрагенты"]),
        ("partner", ["Контрагенты"]),
        ("STRASSE", ["Контрагенты"]),
        ("%", []),
        ("_", []),
    ],
)
def test_list_objects_literal_casefolded_substring(
    tmp_path: Path, query: str, expected: list[str]
) -> None:
    db = SQLiteIndexer(tmp_path / "metadata.db")
    db.init_schema()
    config_id = db.upsert_configuration(ConfigurationInfo(name="Test"))
    obj = MetadataObject(
        object_type="Catalog",
        name="Контрагенты",
        synonym="Поставщики",
        comment="Business Partners, Straße",
    )
    db.upsert_object(config_id, obj, tmp_path / "partners.md")

    assert [row.name for row in db.list_objects(query=query)] == expected


def test_list_objects_matches_literal_percent_and_underscore(tmp_path: Path) -> None:
    db = SQLiteIndexer(tmp_path / "metadata.db")
    db.init_schema()
    config_id = db.upsert_configuration(ConfigurationInfo(name="Test"))
    for obj in (
        MetadataObject(object_type="Catalog", name="Скидки", comment="10%"),
        MetadataObject(object_type="Catalog", name="Товар_1"),
    ):
        db.upsert_object(config_id, obj, tmp_path / f"{obj.name}.md")

    assert [row.name for row in db.list_objects(query="%")] == ["Скидки"]
    assert [row.name for row in db.list_objects(query="_", limit=1)] == ["Товар_1"]


def test_get_object_detail_attributes_count_object_level_only(tmp_path: Path) -> None:
    path = FIXTURES / "Catalogs" / "Номенклатура.xml"
    obj = parse_metadata_file(path, "Catalog", source_root=FIXTURES)
    assert len(obj.attributes) == 1
    assert len(obj.tabular_sections) == 1
    assert len(obj.tabular_sections[0].attributes) == 1

    db = SQLiteIndexer(tmp_path / "metadata.db")
    db.init_schema()
    config_id = db.upsert_configuration(ConfigurationInfo(name="Test"))
    db.upsert_object(config_id, obj, tmp_path / "nomenclature.md")

    with db.connect() as conn:
        total_rows = int(conn.execute("SELECT count(*) FROM attributes").fetchone()[0])
    assert total_rows == len(obj.attributes) + len(obj.tabular_sections[0].attributes)

    detail = db.get_object_detail("Catalog", "Номенклатура", config_id=config_id)
    assert detail is not None
    assert detail["attributes_count"] == len(obj.attributes)
    assert detail["tabular_sections_count"] == 1


def test_get_object_fields_includes_task_addressing_and_journal_columns(tmp_path: Path) -> None:
    db = SQLiteIndexer(tmp_path / "metadata.db")
    db.init_schema()
    config_id = db.upsert_configuration(ConfigurationInfo(name="Test"))

    task = parse_metadata_file(
        FIXTURES / "Tasks" / "ЗадачаИсполнителя.xml",
        "Task",
        source_root=FIXTURES,
    )
    db.upsert_object(config_id, task, tmp_path / "task.md")
    task_fields = db.get_object_fields("Task", "ЗадачаИсполнителя", config_id=config_id)
    assert task_fields is not None
    task_names = [str(row["name"]) for row in task_fields["attributes"]]  # type: ignore[index]
    assert task_names == ["Важность", "Исполнитель"]
    task_detail = db.get_object_detail("Task", "ЗадачаИсполнителя", config_id=config_id)
    assert task_detail is not None
    assert task_detail["attributes_count"] == 1

    journal = parse_metadata_file(
        FIXTURES / "DocumentJournals" / "ЖурналПродаж.xml",
        "DocumentJournal",
        source_root=FIXTURES,
    )
    db.upsert_object(config_id, journal, tmp_path / "journal.md")
    journal_fields = db.get_object_fields("DocumentJournal", "ЖурналПродаж", config_id=config_id)
    assert journal_fields is not None
    journal_names = [str(row["name"]) for row in journal_fields["attributes"]]  # type: ignore[index]
    assert journal_names == ["Сумма"]
    journal_detail = db.get_object_detail("DocumentJournal", "ЖурналПродаж", config_id=config_id)
    assert journal_detail is not None
    assert journal_detail["attributes_count"] == 0

    chart = parse_metadata_file(
        FIXTURES / "ChartsOfAccounts" / "Хозрасчетный.xml",
        "ChartOfAccounts",
        source_root=FIXTURES,
    )
    db.upsert_object(config_id, chart, tmp_path / "chart.md")
    chart_fields = db.get_object_fields("ChartOfAccounts", "Хозрасчетный", config_id=config_id)
    assert chart_fields is not None
    chart_names = [str(row["name"]) for row in chart_fields["attributes"]]  # type: ignore[index]
    assert chart_names == ["Комментарий", "Валютный", "УчетПоПодразделениям"]
    chart_detail = db.get_object_detail("ChartOfAccounts", "Хозрасчетный", config_id=config_id)
    assert chart_detail is not None
    assert chart_detail["attributes_count"] == 1


def test_nested_subsystem_identity_is_unique(tmp_path: Path) -> None:
    db = SQLiteIndexer(tmp_path / "metadata.db")
    db.init_schema()
    config_id = db.upsert_configuration(ConfigurationInfo(name="Test"))
    top = parse_metadata_file(FIXTURES / "Subsystems" / "Розница.xml", "Subsystem")
    nested = parse_metadata_file(
        FIXTURES / "Subsystems" / "Продажи" / "Subsystems" / "Розница.xml",
        "Subsystem",
    )
    db.upsert_object(config_id, top, tmp_path / "retail.md")
    db.upsert_object(config_id, nested, tmp_path / "sales-retail.md")
    names = {row.name for row in db.list_objects(object_type="Subsystem", config_id=config_id)}
    assert names == {"Розница", "Продажи/Розница"}
