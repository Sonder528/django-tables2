import sys
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tests.app.settings')

import django
django.setup()

print("=" * 60)
print("Django Environment Test")
print("=" * 60)

from django.test import RequestFactory

from django_tables2 import Table, TableViewConfig, TableViewMixin
from django_tables2.views_config import (
    ViewConfigRequestConfig,
    generate_share_url,
    generate_encoded_share_url,
    decode_share_url,
)
import django_tables2 as tables

from tests.app.models import Region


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


def build_request(path="/"):
    from io import StringIO
    from django.core.handlers.wsgi import WSGIRequest
    from django.test.client import FakePayload
    
    path, _, querystring = path.partition("?")
    return WSGIRequest({
        "CONTENT_TYPE": "text/html; charset=utf-8",
        "PATH_INFO": path,
        "QUERY_STRING": querystring,
        "REMOTE_ADDR": "127.0.0.1",
        "REQUEST_METHOD": "GET",
        "SCRIPT_NAME": "",
        "SERVER_NAME": "testserver",
        "SERVER_PORT": "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": "http",
        "wsgi.input": FakePayload(b""),
        "wsgi.errors": StringIO(),
        "wsgi.multiprocess": True,
        "wsgi.multithread": False,
        "wsgi.run_once": False,
    })


print("\n[Test 1] ViewConfigRequestConfig with pagination")
print("-" * 60)

view_config = TableViewConfig(page=2, per_page=2)
request = build_request("/")

table = SimpleTable(MEMORY_DATA)
config = ViewConfigRequestConfig(request, paginate=True, view_config=view_config)
config.configure(table)

print(f"  Config page=2, per_page=2")
print(f"  Table page.number: {table.page.number}")
print(f"  Table paginator.per_page: {table.paginator.per_page}")

assert table.page.number == 2, "Pagination from view_config failed"
assert table.paginator.per_page == 2, "Pagination from view_config failed"
print("  ✓ Pagination from view_config PASSED")


print("\n[Test 2] URL parameters override view_config")
print("-" * 60)

view_config2 = TableViewConfig(page=2, per_page=2)
request2 = build_request("/?page=1&per_page=1")

table2 = SimpleTable(MEMORY_DATA)
config2 = ViewConfigRequestConfig(request2, paginate=True, view_config=view_config2)
config2.configure(table2)

print(f"  view_config: page=2, per_page=2")
print(f"  URL: ?page=1&per_page=1")
print(f"  Table page.number: {table2.page.number}")
print(f"  Table paginator.per_page: {table2.paginator.per_page}")

assert table2.page.number == 1, "URL override failed"
assert table2.paginator.per_page == 1, "URL override failed"
print("  ✓ URL parameters override view_config PASSED")


print("\n[Test 3] TableViewMixin with URL parameters")
print("-" * 60)

class TestView(TableViewMixin, tables.SingleTableMixin):
    table_class = SimpleTable
    table_pagination = {"per_page": 10}

    def get_table_data(self):
        return MEMORY_DATA

request3 = build_request("/?sort=-name&page=2&cols=name")
view3 = TestView()
view3.request = request3

config3 = view3.get_view_config()
print(f"  URL: ?sort=-name&page=2&cols=name")
print(f"  Extracted config:")
print(f"    order_by: {config3.order_by}")
print(f"    page: {config3.page}")
print(f"    visible_columns: {config3.visible_columns}")

assert config3.order_by == ["-name"], "TableViewMixin failed"
assert config3.page == 2, "TableViewMixin failed"
assert config3.visible_columns == ["name"], "TableViewMixin failed"
print("  ✓ TableViewMixin with URL parameters PASSED")


print("\n[Test 4] TableViewMixin with encoded URL")
print("-" * 60)

original4 = TableViewConfig(
    order_by=["population"],
    page=2,
    per_page=2,
    visible_columns=["name"],
)
encoded4 = original4.to_base64()

request4 = build_request(f"/?v={encoded4}")
view4 = TestView()
view4.request = request4

config4 = view4.get_view_config()
print(f"  Original config:")
print(f"    order_by: {original4.order_by}")
print(f"    page: {original4.page}")
print(f"    per_page: {original4.per_page}")
print(f"    visible_columns: {original4.visible_columns}")
print(f"  Encoded URL: ?v={encoded4[:40]}...")
print(f"  Decoded config:")
print(f"    order_by: {config4.order_by}")
print(f"    page: {config4.page}")
print(f"    per_page: {config4.per_page}")
print(f"    visible_columns: {config4.visible_columns}")

assert config4.order_by == original4.order_by, "Encoded URL failed"
assert config4.page == original4.page, "Encoded URL failed"
assert config4.per_page == original4.per_page, "Encoded URL failed"
assert config4.visible_columns == original4.visible_columns, "Encoded URL failed"
print("  ✓ TableViewMixin with encoded URL PASSED")


print("\n[Test 5] TableViewMixin.get_table() applies config")
print("-" * 60)

request5 = build_request("/?sort=-name&page=2&cols=name")
view5 = TestView()
view5.request = request5

table5 = view5.get_table()
print(f"  URL: ?sort=-name&page=2&cols=name")
print(f"  Table order_by: {list(table5.order_by)}")
print(f"  Table page.number: {table5.page.number}")
print(f"  Table columns visible:")
for col in table5.columns.iterall():
    print(f"    {col.name}: visible={col.visible}")

assert list(table5.order_by) == ["-name"], "get_table() failed"
assert table5.page.number == 2, "get_table() failed"
assert table5.columns["name"].visible == True, "get_table() failed"
assert table5.columns["population"].visible == False, "get_table() failed"
print("  ✓ TableViewMixin.get_table() applies config PASSED")


print("\n[Test 6] Full integration: Generate share URL -> Decode -> Apply")
print("-" * 60)

request6 = build_request("/test/")
table6 = SimpleTable(MEMORY_DATA)
table6.order_by = ["-name"]
table6.columns.hide("population")

share_url = generate_share_url(request6, table6)
encoded_url = generate_encoded_share_url(request6, table6, include_page=False)

print(f"  Table state:")
print(f"    order_by: {list(table6.order_by)}")
print(f"    visible columns: name")
print(f"    hidden columns: population")
print(f"  Standard share URL: {share_url}")
print(f"  Encoded share URL: {encoded_url[:50]}...")

from urllib.parse import urlparse, parse_qs

parsed_encoded = urlparse(encoded_url)
params_encoded = parse_qs(parsed_encoded.query)
encoded_val = params_encoded.get("v", [None])[0]

decoded6 = decode_share_url({"v": encoded_val})
print(f"  Decoded from encoded URL:")
print(f"    order_by: {decoded6.order_by}")
print(f"    visible_columns: {decoded6.visible_columns}")
print(f"    hidden_columns: {decoded6.hidden_columns}")

assert decoded6.order_by == ["-name"], "Share URL decode failed"
assert decoded6.visible_columns == ["name"], "Share URL decode failed"
assert decoded6.hidden_columns == ["population"], "Share URL decode failed"
print("  ✓ Full integration PASSED")


print("\n" + "=" * 60)
print("ALL DJANGO TESTS PASSED!")
print("=" * 60)
