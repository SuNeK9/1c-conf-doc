from pathlib import Path

from onec_conf_doc.parser.scanner import object_dir_for_xml, scan_export
from onec_conf_doc.parser.xml_parser import parse_configuration, parse_metadata_file

FIXTURES = Path(__file__).parent / "fixtures" / "export_minimal"


def test_scan_export_finds_objects() -> None:
    refs = scan_export(FIXTURES)
    names = {(r.object_type, r.name) for r in refs}
    assert ("Catalog", "Номенклатура") in names
    assert ("Document", "РеализацияТоваров") in names
    assert ("Enum", "ВидыОпераций") in names
    assert ("Report", "ТестовыйОтчет") in names
    assert ("InformationRegister", "КадроваяИсторияСотрудников") in names
    assert ("Role", "ТестоваяРоль") in names
    assert ("Constant", "ОсновнойСклад") in names
    assert ("DefinedType", "ДенежнаяСумма") in names
    assert ("CommonAttribute", "Организация") in names
    assert ("Subsystem", "Продажи") in names
    assert ("Subsystem", "Розница") in names
    assert ("Subsystem", "Продажи/Розница") in names
    assert ("Task", "ЗадачаИсполнителя") in names
    assert ("ChartOfAccounts", "Хозрасчетный") in names
    assert ("DocumentJournal", "ЖурналПродаж") in names


def test_parse_catalog() -> None:
    path = FIXTURES / "Catalogs" / "Номенклатура.xml"
    obj = parse_metadata_file(path, "Catalog", source_root=FIXTURES)
    assert obj.name == "Номенклатура"
    assert obj.synonym == "Номенклатура"
    assert obj.comment == "Справочник товаров"
    assert len(obj.attributes) == 1
    assert obj.attributes[0].name == "Артикул"
    assert obj.attributes[0].is_required is True
    assert len(obj.tabular_sections) == 1
    assert obj.tabular_sections[0].attributes[0].name == "Значение"
    assert any(f.name == "ФормаЭлемента" for f in obj.forms)
    assert any(p.title == "Пояснение" for p in obj.help_pages)


def test_parse_document() -> None:
    path = FIXTURES / "Documents" / "РеализацияТоваров.xml"
    obj = parse_metadata_file(path, "Document", source_root=FIXTURES)
    assert obj.name == "РеализацияТоваров"
    assert obj.attributes[0].type_repr == "CatalogRef.Контрагенты"


def test_parse_enum() -> None:
    path = FIXTURES / "Enums" / "ВидыОпераций.xml"
    obj = parse_metadata_file(path, "Enum", source_root=FIXTURES)
    assert len(obj.enum_values) == 1
    assert obj.enum_values[0].name == "Продажа"


def test_parse_report_module_and_dcs_queries() -> None:
    path = FIXTURES / "Reports" / "ТестовыйОтчет.xml"
    obj = parse_metadata_file(path, "Report", source_root=FIXTURES)
    assert obj.name == "ТестовыйОтчет"
    assert "ПриКомпоновкеРезультата" in obj.object_module
    assert obj.main_dcs_name == "ОсновнаяСхемаКомпоновкиДанных"
    assert len(obj.dcs_queries) == 2
    assert obj.dcs_queries[0].dataset_name == "НаборДанных1"
    assert "Справочник.Номенклатура" in obj.dcs_queries[0].query_text
    assert obj.dcs_queries[1].dataset_name == "НаборДанных2"
    assert "Справочник.Контрагенты" in obj.dcs_queries[1].query_text


def test_parse_catalog_has_no_report_fields() -> None:
    path = FIXTURES / "Catalogs" / "Номенклатура.xml"
    obj = parse_metadata_file(path, "Catalog", source_root=FIXTURES)
    assert obj.object_module == ""
    assert obj.dcs_queries == []


def test_parse_configuration() -> None:
    info = parse_configuration(FIXTURES / "Configuration.xml")
    assert info.name == "ТестоваяКонфигурация"
    assert info.synonym == "Тестовая конфигурация"
    assert info.version == "1.0.0.1"


def test_parse_information_register() -> None:
    path = FIXTURES / "InformationRegisters" / "КадроваяИсторияСотрудников.xml"
    obj = parse_metadata_file(path, "InformationRegister", source_root=FIXTURES)
    assert obj.name == "КадроваяИсторияСотрудников"
    assert obj.synonym == "Кадровая история сотрудников"
    assert obj.register_periodicity == "Second"
    assert obj.register_write_mode == "RecorderSubordinate"
    assert len(obj.dimensions) == 5
    dim_names = {d.name for d in obj.dimensions}
    assert dim_names == {
        "Сотрудник",
        "Подразделение",
        "Должность",
        "ВидСобытия",
        "ГоловнаяОрганизация",
    }
    assert obj.dimensions[0].type_repr == "CatalogRef.Сотрудники"
    assert obj.attributes == []
    assert len(obj.resources) == 1
    assert obj.resources[0].name == "КоличествоСтавок"
    assert obj.resources[0].synonym == "Количество ставок"
    assert obj.resources[0].type_repr == "xs:decimal"


def test_parse_role_with_rights() -> None:
    path = FIXTURES / "Roles" / "ТестоваяРоль.xml"
    obj = parse_metadata_file(path, "Role", source_root=FIXTURES)
    assert obj.name == "ТестоваяРоль"
    assert obj.synonym == "Тестовая роль"
    assert obj.comment == "Роль для тестов"
    assert obj.role_rights is not None
    assert obj.role_rights.set_for_new_objects is False
    assert obj.role_rights.set_for_attributes_by_default is True
    assert len(obj.role_rights.objects) == 3

    by_name = {item.name: item for item in obj.role_rights.objects}
    catalog = by_name["Catalog.Номенклатура"]
    assert [right.name for right in catalog.rights] == ["Read", "View"]

    document = by_name["Document.РеализацияТоваров"]
    assert document.rights[0].restriction == "Где Сотрудник = &ТекущийСотрудник"

    configuration = by_name["Configuration.ТестоваяКонфигурация"]
    assert [right.name for right in configuration.rights] == ["ThinClient", "WebClient"]


def test_parse_constant_value_type() -> None:
    path = FIXTURES / "Constants" / "ОсновнойСклад.xml"
    obj = parse_metadata_file(path, "Constant", source_root=FIXTURES)
    assert obj.name == "ОсновнойСклад"
    assert obj.value_type == "CatalogRef.Склады"


def test_parse_defined_type_value_type() -> None:
    path = FIXTURES / "DefinedTypes" / "ДенежнаяСумма.xml"
    obj = parse_metadata_file(path, "DefinedType", source_root=FIXTURES)
    assert obj.value_type == "xs:decimal"


def test_parse_common_attribute_type_and_content() -> None:
    path = FIXTURES / "CommonAttributes" / "Организация.xml"
    obj = parse_metadata_file(path, "CommonAttribute", source_root=FIXTURES)
    assert obj.value_type == "CatalogRef.Организации"
    assert obj.content == ["Catalog.Номенклатура"]


def test_parse_subsystem_content_and_nested_identity() -> None:
    sales = parse_metadata_file(
        FIXTURES / "Subsystems" / "Продажи.xml",
        "Subsystem",
        source_root=FIXTURES,
    )
    assert sales.name == "Продажи"
    assert sales.content == ["Catalog.Номенклатура", "Document.РеализацияТоваров"]

    nested_path = FIXTURES / "Subsystems" / "Продажи" / "Subsystems" / "Розница.xml"
    nested = parse_metadata_file(nested_path, "Subsystem", source_root=FIXTURES)
    assert nested.name == "Продажи/Розница"
    assert nested.synonym == "Розничные продажи"
    assert nested.content == ["Document.РеализацияТоваров"]
    assert object_dir_for_xml(nested_path) == nested_path.with_suffix("")
    assert any("HTML-справка вложенной подсистемы" in page.content_md for page in nested.help_pages)

    top_retail = parse_metadata_file(
        FIXTURES / "Subsystems" / "Розница.xml",
        "Subsystem",
        source_root=FIXTURES,
    )
    assert top_retail.name == "Розница"
    assert top_retail.synonym == "Розница верхнего уровня"


def test_parse_nested_subsystem_uses_scanner_name() -> None:
    nested_path = FIXTURES / "Subsystems" / "Продажи" / "Subsystems" / "Розница.xml"
    obj = parse_metadata_file(
        nested_path,
        "Subsystem",
        source_root=FIXTURES,
        name="Продажи/Розница",
    )
    assert obj.name == "Продажи/Розница"


def test_parse_task_addressing_attribute() -> None:
    path = FIXTURES / "Tasks" / "ЗадачаИсполнителя.xml"
    obj = parse_metadata_file(path, "Task", source_root=FIXTURES)
    assert [attr.name for attr in obj.attributes] == ["Важность"]
    assert [attr.name for attr in obj.addressing_attributes] == ["Исполнитель"]
    assert obj.addressing_attributes[0].type_repr == "CatalogRef.Пользователи"


def test_parse_chart_of_accounts_flags() -> None:
    path = FIXTURES / "ChartsOfAccounts" / "Хозрасчетный.xml"
    obj = parse_metadata_file(path, "ChartOfAccounts", source_root=FIXTURES)
    assert [attr.name for attr in obj.attributes] == ["Комментарий"]
    assert [flag.name for flag in obj.accounting_flags] == ["Валютный"]
    assert [flag.name for flag in obj.ext_dimension_accounting_flags] == ["УчетПоПодразделениям"]


def test_parse_document_journal_columns_and_registered_documents() -> None:
    path = FIXTURES / "DocumentJournals" / "ЖурналПродаж.xml"
    obj = parse_metadata_file(path, "DocumentJournal", source_root=FIXTURES)
    assert obj.attributes == []
    assert [col.name for col in obj.columns] == ["Сумма"]
    assert obj.columns[0].type_repr == "xs:decimal"
    assert obj.registered_documents == ["Document.РеализацияТоваров"]
