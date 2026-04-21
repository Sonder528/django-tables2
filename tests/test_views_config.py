import json

from django.test import RequestFactory, TestCase
from django.test.utils import override_settings

import django_tables2 as tables
from django_tables2 import Table, TableViewConfig, TableViewMixin
from django_tables2.views_config import (
    ViewConfigRequestConfig,
    decode_share_url,
    generate_encoded_share_url,
    generate_share_url,
)

from .app.models import Region
from .utils import build_request


MEMORY_DATA = [
    {"name": "Queensland", "population": 5000000},
    {"name": "New South Wales", "population": 8000000},
    {"name": "Victoria", "population": 6500000},
    {"name": "Tasmania", "population": 500000},
]


class SimpleTable(Table):
    name = tables.Column()
    population = tables.Column()

    class Meta:
        template_name = "django_tables2/table.html"


class TableViewConfigTest(TestCase):
    def test_default_values(self):
        config = TableViewConfig()
        self.assertEqual(config.name, "")
        self.assertEqual(config.order_by, [])
        self.assertEqual(config.page, 1)
        self.assertEqual(config.per_page, 25)
        self.assertEqual(config.visible_columns, [])
        self.assertEqual(config.hidden_columns, [])
        self.assertEqual(config.extra_data, {})

    def test_to_dict_and_from_dict(self):
        original = TableViewConfig(
            name="My View",
            order_by=["name", "-population"],
            page=2,
            per_page=10,
            visible_columns=["name"],
            hidden_columns=["population"],
            extra_data={"filter": "active"},
        )

        data = original.to_dict()
        self.assertEqual(data["name"], "My View")
        self.assertEqual(data["order_by"], ["name", "-population"])
        self.assertEqual(data["page"], 2)
        self.assertEqual(data["per_page"], 10)
        self.assertEqual(data["visible_columns"], ["name"])
        self.assertEqual(data["hidden_columns"], ["population"])
        self.assertEqual(data["extra_data"], {"filter": "active"})

        restored = TableViewConfig.from_dict(data)
        self.assertEqual(restored.name, original.name)
        self.assertEqual(restored.order_by, original.order_by)
        self.assertEqual(restored.page, original.page)
        self.assertEqual(restored.per_page, original.per_page)
        self.assertEqual(restored.visible_columns, original.visible_columns)
        self.assertEqual(restored.hidden_columns, original.hidden_columns)
        self.assertEqual(restored.extra_data, original.extra_data)

    def test_to_json_and_from_json(self):
        original = TableViewConfig(
            name="Test View",
            order_by=["-name"],
            page=3,
            per_page=20,
        )

        json_str = original.to_json()
        self.assertIsInstance(json_str, str)

        parsed = json.loads(json_str)
        self.assertEqual(parsed["name"], "Test View")

        restored = TableViewConfig.from_json(json_str)
        self.assertEqual(restored.name, "Test View")
        self.assertEqual(restored.order_by, ["-name"])

    def test_from_json_invalid(self):
        config = TableViewConfig.from_json("invalid json")
        self.assertEqual(config.name, "")
        self.assertEqual(config.order_by, [])

    def test_to_base64_and_from_base64(self):
        original = TableViewConfig(
            name="Shared View",
            order_by=["population"],
            page=1,
            per_page=25,
            visible_columns=["name", "population"],
        )

        encoded = original.to_base64()
        self.assertIsInstance(encoded, str)

        restored = TableViewConfig.from_base64(encoded)
        self.assertEqual(restored.name, "Shared View")
        self.assertEqual(restored.order_by, ["population"])
        self.assertEqual(restored.visible_columns, ["name", "population"])

    def test_from_base64_invalid(self):
        config = TableViewConfig.from_base64("invalid!!!")
        self.assertEqual(config.name, "")

    def test_to_query_params(self):
        config = TableViewConfig(
            name="MyView",
            order_by=["-name", "population"],
            page=2,
            per_page=10,
            visible_columns=["name"],
            hidden_columns=["population"],
        )

        params = config.to_query_params()
        self.assertEqual(params["sort"], "-name,population")
        self.assertEqual(params["page"], "2")
        self.assertEqual(params["per_page"], "10")
        self.assertEqual(params["cols"], "name")
        self.assertEqual(params["hidden"], "population")
        self.assertEqual(params["view"], "MyView")

    def test_to_query_params_with_prefix(self):
        config = TableViewConfig(
            order_by=["name"],
            page=2,
        )

        params = config.to_query_params(prefix="table1-")
        self.assertEqual(params["table1-sort"], "name")
        self.assertEqual(params["table1-page"], "2")

    def test_from_query_params(self):
        params = {
            "sort": "-name,population",
            "page": "3",
            "per_page": "15",
            "cols": "name,population",
            "hidden": "id",
            "view": "SavedView",
        }

        config = TableViewConfig.from_query_params(params)
        self.assertEqual(config.order_by, ["-name", "population"])
        self.assertEqual(config.page, 3)
        self.assertEqual(config.per_page, 15)
        self.assertEqual(config.visible_columns, ["name", "population"])
        self.assertEqual(config.hidden_columns, ["id"])
        self.assertEqual(config.name, "SavedView")

    def test_from_query_params_with_prefix(self):
        params = {
            "t1-sort": "name",
            "t1-page": "2",
            "sort": "population",
        }

        config = TableViewConfig.from_query_params(params, prefix="t1-")
        self.assertEqual(config.order_by, ["name"])
        self.assertEqual(config.page, 2)

    def test_from_query_params_invalid_values(self):
        params = {
            "page": "invalid",
            "per_page": "not-a-number",
        }

        config = TableViewConfig.from_query_params(params)
        self.assertEqual(config.page, 1)
        self.assertEqual(config.per_page, 25)

    def test_from_table(self):
        table = SimpleTable(MEMORY_DATA)
        table.order_by = ["-name", "population"]

        config = TableViewConfig.from_table(table, name="Test View")
        self.assertEqual(config.name, "Test View")
        self.assertEqual(config.order_by, ["-name", "population"])
        self.assertEqual(config.visible_columns, ["name", "population"])
        self.assertEqual(config.hidden_columns, [])

    def test_from_table_with_hidden_columns(self):
        table = SimpleTable(MEMORY_DATA)
        table.columns.hide("population")

        config = TableViewConfig.from_table(table)
        self.assertEqual(config.visible_columns, ["name"])
        self.assertEqual(config.hidden_columns, ["population"])

    def test_apply_to_table(self):
        config = TableViewConfig(
            order_by=["-population"],
            visible_columns=["name"],
            hidden_columns=[],
        )

        table = SimpleTable(MEMORY_DATA)
        config.apply_to_table(table)

        self.assertEqual(list(table.order_by), ["-population"])
        self.assertTrue(table.columns["name"].visible)
        self.assertFalse(table.columns["population"].visible)


class ShareUrlTest(TestCase):
    def test_generate_share_url(self):
        request = build_request("/test/")
        table = SimpleTable(MEMORY_DATA)
        table.order_by = ["name"]

        url = generate_share_url(request, table)
        self.assertIn("/test/", url)
        self.assertIn("sort=name", url)

    def test_generate_share_url_without_request(self):
        table = SimpleTable(MEMORY_DATA)
        table.order_by = ["-name"]

        url = generate_share_url(None, table)
        self.assertIn("?", url)
        self.assertIn("sort=-name", url)

    def test_generate_encoded_share_url(self):
        request = build_request("/test/")
        table = SimpleTable(MEMORY_DATA)
        table.order_by = ["name"]

        url = generate_encoded_share_url(request, table)
        self.assertIn("/test/", url)
        self.assertIn("?v=", url)

    def test_decode_share_url(self):
        original = TableViewConfig(
            name="Shared",
            order_by=["-name"],
            visible_columns=["name", "population"],
        )

        encoded = original.to_base64()
        decoded = decode_share_url({"v": encoded})

        self.assertIsNotNone(decoded)
        self.assertEqual(decoded.name, "Shared")
        self.assertEqual(decoded.order_by, ["-name"])

    def test_decode_share_url_no_param(self):
        decoded = decode_share_url({})
        self.assertIsNone(decoded)

    def test_decode_share_url_invalid(self):
        decoded = decode_share_url({"v": "invalid!!!"})
        self.assertIsNone(decoded)


class TestTableViewMixin(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for region in MEMORY_DATA:
            Region.objects.create(**region)

    def test_get_view_config_from_query_params(self):
        class TestView(TableViewMixin, tables.SingleTableMixin):
            table_class = SimpleTable

            def get_table_data(self):
                return Region.objects.all()

        request = build_request("/?sort=-name&page=2&per_page=10")
        view = TestView()
        view.request = request

        config = view.get_view_config()
        self.assertIsNotNone(config)
        self.assertEqual(config.order_by, ["-name"])
        self.assertEqual(config.page, 2)
        self.assertEqual(config.per_page, 10)

    def test_get_view_config_from_encoded_param(self):
        class TestView(TableViewMixin, tables.SingleTableMixin):
            table_class = SimpleTable

            def get_table_data(self):
                return Region.objects.all()

        original = TableViewConfig(
            order_by=["population"],
            page=3,
            visible_columns=["name"],
        )
        encoded = original.to_base64()

        request = build_request(f"/?v={encoded}")
        view = TestView()
        view.request = request

        config = view.get_view_config()
        self.assertIsNotNone(config)
        self.assertEqual(config.order_by, ["population"])
        self.assertEqual(config.page, 3)
        self.assertEqual(config.visible_columns, ["name"])

    def test_get_table_identifier_with_table_class(self):
        class TestView(TableViewMixin, tables.SingleTableMixin):
            table_class = SimpleTable

            def get_table_data(self):
                return Region.objects.all()

        view = TestView()
        identifier = view.get_table_identifier()

        self.assertIn("SimpleTable", identifier)

    def test_get_table_identifier_without_table_class(self):
        class MyCustomView(TableViewMixin):
            pass

        view = MyCustomView()
        identifier = view.get_table_identifier()

        self.assertEqual(identifier, "MyCustomView")


class TableViewConfigIntegrationTest(TestCase):
    def test_full_cycle_save_and_restore(self):
        original_config = TableViewConfig(
            name="My Custom View",
            order_by=["-name", "population"],
            page=5,
            per_page=50,
            visible_columns=["name"],
            hidden_columns=["population"],
            extra_data={"theme": "dark", "filters": {"active": True}},
        )

        encoded = original_config.to_base64()
        restored = TableViewConfig.from_base64(encoded)

        self.assertEqual(restored.name, original_config.name)
        self.assertEqual(restored.order_by, original_config.order_by)
        self.assertEqual(restored.page, original_config.page)
        self.assertEqual(restored.per_page, original_config.per_page)
        self.assertEqual(restored.visible_columns, original_config.visible_columns)
        self.assertEqual(restored.hidden_columns, original_config.hidden_columns)
        self.assertEqual(restored.extra_data, original_config.extra_data)

    def test_query_params_round_trip(self):
        config = TableViewConfig(
            order_by=["name", "-population"],
            page=3,
            per_page=15,
            visible_columns=["name", "population"],
        )

        params = config.to_query_params(prefix="t-")
        restored = TableViewConfig.from_query_params(params, prefix="t-")

        self.assertEqual(restored.order_by, config.order_by)
        self.assertEqual(restored.page, config.page)
        self.assertEqual(restored.per_page, config.per_page)
        self.assertEqual(restored.visible_columns, config.visible_columns)


class ViewConfigRequestConfigTest(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for region in MEMORY_DATA:
            Region.objects.create(**region)

    def test_apply_view_config_sorting(self):
        request = build_request("/")
        view_config = TableViewConfig(
            order_by=["-name"],
            visible_columns=["name"],
        )

        table = SimpleTable(Region.objects.all())
        config = ViewConfigRequestConfig(request, paginate=True, view_config=view_config)
        config.configure(table)

        self.assertEqual(list(table.order_by), ["-name"])
        self.assertTrue(table.columns["name"].visible)
        self.assertFalse(table.columns["population"].visible)

    def test_url_sort_overrides_view_config(self):
        view_config = TableViewConfig(order_by=["-name"])
        request = build_request("/?sort=population")

        table = SimpleTable(Region.objects.all())
        config = ViewConfigRequestConfig(request, paginate=True, view_config=view_config)
        config.configure(table)

        self.assertEqual(list(table.order_by), ["population"])

    def test_view_config_pagination(self):
        view_config = TableViewConfig(page=2, per_page=2)
        request = build_request("/")

        table = SimpleTable(Region.objects.all())
        config = ViewConfigRequestConfig(request, paginate=True, view_config=view_config)
        config.configure(table)

        self.assertTrue(hasattr(table, "page"))
        self.assertEqual(table.page.number, 2)
        self.assertEqual(table.paginator.per_page, 2)

    def test_url_pagination_overrides_view_config(self):
        view_config = TableViewConfig(page=2, per_page=2)
        request = build_request("/?page=1&per_page=1")

        table = SimpleTable(Region.objects.all())
        config = ViewConfigRequestConfig(request, paginate=True, view_config=view_config)
        config.configure(table)

        self.assertEqual(table.page.number, 1)
        self.assertEqual(table.paginator.per_page, 1)

    def test_no_pagination(self):
        view_config = TableViewConfig(page=2, per_page=2)
        request = build_request("/")

        table = SimpleTable(Region.objects.all())
        config = ViewConfigRequestConfig(request, paginate=False, view_config=view_config)
        config.configure(table)

        self.assertFalse(hasattr(table, "page"))


class CoreScenarioTest(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for region in MEMORY_DATA:
            Region.objects.create(**region)

    def test_scenario_1_save_view_state(self):
        original_config = TableViewConfig(
            name="My Favorite View",
            order_by=["-population"],
            page=1,
            per_page=10,
            visible_columns=["name", "population"],
            extra_data={"note": "Sorted by population descending"},
        )

        json_str = original_config.to_json()
        saved_config = TableViewConfig.from_json(json_str)

        self.assertEqual(saved_config.name, "My Favorite View")
        self.assertEqual(saved_config.order_by, ["-population"])
        self.assertEqual(saved_config.visible_columns, ["name", "population"])
        self.assertEqual(saved_config.extra_data, {"note": "Sorted by population descending"})

    def test_scenario_2_refresh_and_restore_from_url(self):
        class TestView(TableViewMixin, tables.SingleTableMixin):
            table_class = SimpleTable
            table_pagination = {"per_page": 2}

            def get_table_data(self):
                return Region.objects.all()

        request = build_request("/?sort=-name&page=2&cols=name")
        view = TestView()
        view.request = request

        table = view.get_table()

        self.assertEqual(list(table.order_by), ["-name"])
        self.assertEqual(table.page.number, 2)
        self.assertTrue(table.columns["name"].visible)
        self.assertFalse(table.columns["population"].visible)

    def test_scenario_3_share_encoded_url(self):
        original_config = TableViewConfig(
            order_by=["population"],
            page=2,
            per_page=2,
            visible_columns=["name"],
        )
        encoded = original_config.to_base64()

        class TestView(TableViewMixin, tables.SingleTableMixin):
            table_class = SimpleTable
            table_pagination = {"per_page": 10}

            def get_table_data(self):
                return Region.objects.all()

        request = build_request(f"/?v={encoded}")
        view = TestView()
        view.request = request

        table = view.get_table()

        self.assertEqual(list(table.order_by), ["population"])
        self.assertEqual(table.page.number, 2)
        self.assertEqual(table.paginator.per_page, 2)
        self.assertTrue(table.columns["name"].visible)
        self.assertFalse(table.columns["population"].visible)

    def test_scenario_4_generate_and_decode_share_url(self):
        table = SimpleTable(Region.objects.all())
        table.order_by = ["-name"]

        share_url = generate_encoded_share_url(None, table, include_page=False)
        self.assertIn("?v=", share_url)

        from urllib.parse import urlparse, parse_qs
        parsed = urlparse(share_url)
        params = parse_qs(parsed.query)
        encoded = params.get("v", [None])[0]

        self.assertIsNotNone(encoded)

        decoded = decode_share_url({"v": encoded})
        self.assertIsNotNone(decoded)
        self.assertEqual(decoded.order_by, ["-name"])
        self.assertEqual(decoded.page, 1)

    def test_scenario_5_column_visibility_toggle(self):
        table = SimpleTable(Region.objects.all())
        self.assertTrue(table.columns["name"].visible)
        self.assertTrue(table.columns["population"].visible)

        config = TableViewConfig(visible_columns=["name"])
        config.apply_to_table(table)

        self.assertTrue(table.columns["name"].visible)
        self.assertFalse(table.columns["population"].visible)

        config2 = TableViewConfig(hidden_columns=["name"])
        config2.apply_to_table(table)

        self.assertFalse(table.columns["name"].visible)

    def test_scenario_6_full_cycle_save_refresh_share(self):
        original_config = TableViewConfig(
            name="Production View",
            order_by=["-population", "name"],
            page=1,
            per_page=5,
            visible_columns=["name", "population"],
        )

        json_str = original_config.to_json()

        restored_config = TableViewConfig.from_json(json_str)
        self.assertEqual(restored_config.name, "Production View")
        self.assertEqual(restored_config.order_by, ["-population", "name"])
        self.assertEqual(restored_config.per_page, 5)
        self.assertEqual(restored_config.visible_columns, ["name", "population"])

        encoded = restored_config.to_base64()

        from_url_config = TableViewConfig.from_base64(encoded)
        self.assertEqual(from_url_config.name, "Production View")
        self.assertEqual(from_url_config.order_by, ["-population", "name"])

        class TestView(TableViewMixin, tables.SingleTableMixin):
            table_class = SimpleTable
            table_pagination = {"per_page": 25}

            def get_table_data(self):
                return Region.objects.all()

        request = build_request(f"/?v={encoded}")
        view = TestView()
        view.request = request

        table = view.get_table()
        self.assertEqual(list(table.order_by), ["-population", "name"])
        self.assertEqual(table.paginator.per_page, 5)


class TableViewConfigEdgeCaseTest(TestCase):
    def test_empty_config(self):
        config = TableViewConfig()
        self.assertEqual(config.to_dict(), {
            "name": "",
            "order_by": [],
            "page": 1,
            "per_page": 25,
            "visible_columns": [],
            "hidden_columns": [],
            "extra_data": {},
        })

    def test_invalid_base64(self):
        config = TableViewConfig.from_base64("invalid!!!")
        self.assertEqual(config.name, "")
        self.assertEqual(config.page, 1)

    def test_invalid_json(self):
        config = TableViewConfig.from_json("not valid json")
        self.assertEqual(config.name, "")

    def test_partial_query_params(self):
        config = TableViewConfig.from_query_params({"sort": "name"})
        self.assertEqual(config.order_by, ["name"])
        self.assertEqual(config.page, 1)
        self.assertEqual(config.per_page, 25)

    def test_prefix_handling(self):
        config = TableViewConfig(
            order_by=["name"],
            page=2,
        )
        params = config.to_query_params(prefix="t1-")

        self.assertEqual(params["t1-sort"], "name")
        self.assertEqual(params["t1-page"], "2")

        restored = TableViewConfig.from_query_params(params, prefix="t1-")
        self.assertEqual(restored.order_by, ["name"])
        self.assertEqual(restored.page, 2)

    def test_visible_columns_overrides_hidden(self):
        table = SimpleTable(MEMORY_DATA)
        self.assertTrue(table.columns["name"].visible)
        self.assertTrue(table.columns["population"].visible)

        config = TableViewConfig(
            visible_columns=["name"],
            hidden_columns=["name"],
        )
        config.apply_to_table(table)

        self.assertTrue(table.columns["name"].visible)
        self.assertFalse(table.columns["population"].visible)
