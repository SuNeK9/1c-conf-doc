from pathlib import Path

import pytest

from onec_conf_doc.models.metadata import ConfigurationInfo, MetadataObject
from onec_conf_doc.storage.sqlite import SQLiteIndexer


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
