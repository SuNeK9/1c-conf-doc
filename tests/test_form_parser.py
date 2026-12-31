from pathlib import Path

import pytest

from onec_conf_doc.parser.form_parser import (
    FormIndex,
    FormParseError,
    parse_form,
    resolve_form_xml_path,
)

FIXTURES = Path(__file__).parent / "fixtures" / "export_minimal"
FORM_XML = FIXTURES / "Catalogs" / "Номенклатура" / "Forms" / "ФормаЭлемента" / "Ext" / "Form.xml"


def test_resolve_catalog_form_path() -> None:
    path = resolve_form_xml_path(FIXTURES, "Catalog", "Номенклатура", "ФормаЭлемента")
    assert path == FORM_XML.resolve()
    assert path.is_file()


def test_parse_hidden_table_and_column() -> None:
    index = parse_form(FORM_XML)
    table = index.get_table("ОстаткиТоваров")
    assert table is not None
    assert table["visible"] is False
    assert table["data_path"] == "ОстаткиТоваров"
    columns = table["columns"]
    assert isinstance(columns, list)
    assert columns
    warehouse = next(col for col in columns if col["name"] == "ОстаткиТоваровСклад")
    assert warehouse["data_path"] == "ОстаткиТоваров.Склад"
    assert warehouse["visible"] is True
    assert warehouse["title"] == "Склад"


def test_list_elements_hidden_table() -> None:
    index = parse_form(FORM_XML)
    hidden = index.list_elements(visible=False)
    names = {item["name"] for item in hidden}
    assert "ОстаткиТоваров" in names
    table = next(item for item in hidden if item["name"] == "ОстаткиТоваров")
    assert table["kind"] == "Table"
    assert table["visible"] is False
    assert table["data_path"] == "ОстаткиТоваров"


def test_get_element_table_attribute() -> None:
    index = parse_form(FORM_XML)

    field = index.get_element("Артикул")
    assert field is not None
    assert field["kind"] == "InputField"
    assert field["visible"] is True
    assert field["enabled"] is True
    assert field["read_only"] is False
    assert field["data_path"] == "Объект.Артикул"
    assert field["parent"] == "ГруппаШапка"
    assert field["title"] == "Артикул"
    assert {"name": "OnChange", "handler": "АртикулПриИзменении"} in field["events"]

    table_card = index.get_element("ОстаткиТоваров")
    assert table_card is not None
    assert table_card["kind"] == "Table"
    assert table_card["visible"] is False
    assert "ОстаткиТоваровСклад" in table_card["children"]
    assert any(col["name"] == "ОстаткиТоваровСклад" for col in table_card["columns"])

    table = index.get_table("ОстаткиТоваров")
    assert table is not None
    assert table["command_bar"] == "ОстаткиТоваровКоманднаяПанель"

    attribute = index.get_attribute("ОстаткиТоваров")
    assert attribute is not None
    assert attribute["type"] == "v8:ValueTable"
    column_names = {col["name"] for col in attribute["columns"]}
    assert "Склад" in column_names
    assert "Количество" in column_names

    overview = index.overview()
    assert overview["element_count"] >= 5
    assert any(item["name"] == "ОстаткиТоваров" for item in overview["tables"])
    assert any(item["name"] == "ОстаткиТоваров" for item in overview["hidden_elements"])
    assert any(item["name"] == "ОстаткиТоваров" for item in overview["attributes"])
    assert any(item["name"] == "ПоказатьОстатки" for item in overview["commands"])

    labels = index.list_elements(kind="LabelDecoration")
    assert any(item["name"] == "ОтображатьОстаткиНадпись" for item in labels)
    assert index.get_element("АртикулКонтекстноеМеню") is None
    assert index.get_element("ОстаткиТоваровСтрокаПоиска") is None


def test_command_bar_buttons_are_indexed() -> None:
    index = parse_form(FORM_XML)

    form_button = index.get_element("ФормаПровести")
    assert form_button is not None
    assert form_button["kind"] == "Button"
    assert form_button["parent"] == ""
    assert index.get_element("ФормаКоманднаяПанель") is None

    table_button = index.get_element("ОстаткиТоваровОбновить")
    assert table_button is not None
    assert table_button["kind"] == "Button"
    assert table_button["parent"] == "ОстаткиТоваров"
    assert index.get_element("ОстаткиТоваровКоманднаяПанель") is None

    table = index.get_table("ОстаткиТоваров")
    assert table is not None
    column_names = {col["name"] for col in table["columns"]}
    assert "ОстаткиТоваровСклад" in column_names
    assert "ОстаткиТоваровКоличество" in column_names
    assert "ОстаткиТоваровОбновить" not in column_names


def test_additional_columns_on_main_attribute() -> None:
    index = parse_form(FORM_XML)
    attribute = index.get_attribute("Объект")
    assert attribute is not None
    extra = next(col for col in attribute["columns"] if col["name"] == "Остаток")
    assert extra["title"] == "Остаток"
    assert extra["type"] == "xs:decimal"
    assert extra.get("table") == "Объект.Товары"

    stock = index.get_attribute("ОстаткиТоваров")
    assert stock is not None
    stock_names = {col["name"] for col in stock["columns"]}
    assert "Склад" in stock_names
    assert "Количество" in stock_names


@pytest.mark.parametrize(
    ("object_name", "form_name"),
    [
        ("../Номенклатура", "ФормаЭлемента"),
        ("Номенклатура", "../ФормаЭлемента"),
        ("Номен/клатура", "ФормаЭлемента"),
        ("Номенклатура", "Форма\\Элемента"),
        ("Номенклатура/../Секрет", "ФормаЭлемента"),
    ],
)
def test_path_traversal_rejected(object_name: str, form_name: str) -> None:
    with pytest.raises(ValueError):
        resolve_form_xml_path(FIXTURES, "Catalog", object_name, form_name)


def test_missing_file_raises() -> None:
    with pytest.raises(FileNotFoundError):
        resolve_form_xml_path(FIXTURES, "Catalog", "Номенклатура", "ФормаСписка")
    with pytest.raises(FileNotFoundError):
        parse_form(FIXTURES / "missing-form.xml")


def test_resolve_common_form_path(tmp_path: Path) -> None:
    form_dir = tmp_path / "CommonForms" / "ФормаНастроек" / "Ext"
    form_dir.mkdir(parents=True)
    form_xml = form_dir / "Form.xml"
    form_xml.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Form xmlns="http://v8.1c.ru/8.3/xcf/logform" version="2.20">'
        "<ChildItems/></Form>",
        encoding="utf-8",
    )
    path = resolve_form_xml_path(tmp_path, "CommonForm", "ФормаНастроек", "ФормаНастроек")
    assert path == form_xml.resolve()
    index = parse_form(path)
    assert isinstance(index, FormIndex)
    assert index.overview()["element_count"] == 0


def test_table_columns_inside_column_group(tmp_path: Path) -> None:
    form_xml = tmp_path / "Form.xml"
    form_xml.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<Form xmlns="http://v8.1c.ru/8.3/xcf/logform" version="2.20">
  <ChildItems>
    <Table name="Товары" id="1">
      <DataPath>Объект.Товары</DataPath>
      <ChildItems>
        <ColumnGroup name="ТоварыГруппа" id="2">
          <ChildItems>
            <InputField name="ТоварыНоменклатура" id="3">
              <DataPath>Объект.Товары.Номенклатура</DataPath>
            </InputField>
          </ChildItems>
        </ColumnGroup>
        <InputField name="ТоварыКоличество" id="4">
          <DataPath>Объект.Товары.Количество</DataPath>
        </InputField>
      </ChildItems>
    </Table>
  </ChildItems>
</Form>
""",
        encoding="utf-8",
    )
    table = parse_form(form_xml).get_table("Товары")
    assert table is not None
    names = [col["name"] for col in table["columns"]]
    assert names == ["ТоварыНоменклатура", "ТоварыКоличество"]


def test_invalid_form_xml_raises(tmp_path: Path) -> None:
    form_xml = tmp_path / "Form.xml"
    form_xml.write_text("<Form>", encoding="utf-8")
    with pytest.raises(FormParseError):
        parse_form(form_xml)
