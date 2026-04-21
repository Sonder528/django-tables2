import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("Testing django-tables2 View Configuration Core Logic")
print("=" * 60)

from django_tables2 import Table, TableViewConfig
import django_tables2 as tables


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


print("\n[Test 1] TableViewConfig Basic Operations")
print("-" * 60)

config = TableViewConfig(
    name="My Test View",
    order_by=["-name", "population"],
    page=2,
    per_page=10,
    visible_columns=["name"],
    hidden_columns=["population"],
    extra_data={"theme": "dark"},
)

print(f"  Created config: {config.name}")
print(f"  Order by: {config.order_by}")
print(f"  Page: {config.page}")
print(f"  Per page: {config.per_page}")
print(f"  Visible columns: {config.visible_columns}")
print(f"  Hidden columns: {config.hidden_columns}")
print(f"  Extra data: {config.extra_data}")

print("\n[Test 2] JSON Serialization")
print("-" * 60)

json_str = config.to_json()
print(f"  JSON: {json_str[:100]}...")

restored = TableViewConfig.from_json(json_str)
print(f"  Restored name: {restored.name}")
print(f"  Restored order_by: {restored.order_by}")
assert restored.name == config.name, "JSON round-trip failed"
assert restored.order_by == config.order_by, "JSON round-trip failed"
print("  ✓ JSON round-trip PASSED")


print("\n[Test 3] Base64 Encoding (for Share URLs)")
print("-" * 60)

encoded = config.to_base64()
print(f"  Encoded (first 50 chars): {encoded[:50]}...")

decoded = TableViewConfig.from_base64(encoded)
print(f"  Decoded name: {decoded.name}")
print(f"  Decoded page: {decoded.page}")
assert decoded.name == config.name, "Base64 round-trip failed"
assert decoded.page == config.page, "Base64 round-trip failed"
print("  ✓ Base64 round-trip PASSED")


print("\n[Test 4] Query Parameters")
print("-" * 60)

params = config.to_query_params()
print(f"  Query params: {params}")

from_query = TableViewConfig.from_query_params(params)
print(f"  From query - order_by: {from_query.order_by}")
print(f"  From query - page: {from_query.page}")
assert from_query.order_by == config.order_by, "Query params round-trip failed"
assert from_query.page == config.page, "Query params round-trip failed"
print("  ✓ Query params round-trip PASSED")


print("\n[Test 5] Query Parameters with Prefix")
print("-" * 60)

params_prefixed = config.to_query_params(prefix="t1-")
print(f"  Prefixed params: {params_prefixed}")

from_prefixed = TableViewConfig.from_query_params(params_prefixed, prefix="t1-")
assert from_prefixed.order_by == config.order_by, "Prefix handling failed"
print("  ✓ Prefix handling PASSED")


print("\n[Test 6] Apply to Table - Column Visibility")
print("-" * 60)

table = SimpleTable(MEMORY_DATA)
print(f"  Initial columns visible:")
for col in table.columns.iterall():
    print(f"    - {col.name}: visible={col.visible}")

config_visible = TableViewConfig(visible_columns=["name"])
config_visible.apply_to_table(table)

print(f"  After applying config (visible_columns=['name']):")
for col in table.columns.iterall():
    print(f"    - {col.name}: visible={col.visible}")

assert table.columns["name"].visible == True, "Column visibility failed"
assert table.columns["population"].visible == False, "Column visibility failed"
print("  ✓ Column visibility PASSED")


print("\n[Test 7] Apply to Table - Sorting")
print("-" * 60)

table2 = SimpleTable(MEMORY_DATA)
print(f"  Initial order_by: {table2.order_by}")

config_sort = TableViewConfig(order_by=["-population"])
config_sort.apply_to_table(table2)

print(f"  After applying config: order_by={list(table2.order_by)}")
assert list(table2.order_by) == ["-population"], "Sorting failed"
print("  ✓ Sorting PASSED")


print("\n[Test 8] Generate Share URL")
print("-" * 60)

from django_tables2.views_config import generate_share_url, generate_encoded_share_url

table3 = SimpleTable(MEMORY_DATA)
table3.order_by = ["name"]

share_url = generate_share_url(None, table3)
print(f"  Standard share URL: {share_url}")

encoded_url = generate_encoded_share_url(None, table3, include_page=False)
print(f"  Encoded share URL: {encoded_url}")

assert "?sort=name" in share_url, "Share URL generation failed"
assert "?v=" in encoded_url, "Encoded URL generation failed"
print("  ✓ Share URL generation PASSED")


print("\n[Test 9] Decode Share URL")
print("-" * 60)

from django_tables2.views_config import decode_share_url
from urllib.parse import urlparse, parse_qs

parsed = urlparse(encoded_url)
params = parse_qs(parsed.query)
encoded = params.get("v", [None])[0]

print(f"  Extracting encoded data from URL...")
decoded = decode_share_url({"v": encoded})

print(f"  Decoded order_by: {decoded.order_by}")
assert decoded.order_by == ["name"], "Decode share URL failed"
print("  ✓ Decode share URL PASSED")


print("\n[Test 10] TableViewConfig.from_table")
print("-" * 60)

table4 = SimpleTable(MEMORY_DATA)
table4.order_by = ["-name"]
table4.columns.hide("population")

from_table = TableViewConfig.from_table(table4, name="From Table")
print(f"  From table - name: {from_table.name}")
print(f"  From table - order_by: {from_table.order_by}")
print(f"  From table - visible_columns: {from_table.visible_columns}")
print(f"  From table - hidden_columns: {from_table.hidden_columns}")

assert from_table.order_by == ["-name"], "from_table failed"
assert from_table.visible_columns == ["name"], "from_table failed"
assert from_table.hidden_columns == ["population"], "from_table failed"
print("  ✓ from_table PASSED")


print("\n[Test 11] Full Cycle: Create -> Save -> Share -> Load -> Apply")
print("-" * 60)

original = TableViewConfig(
    name="Production View",
    order_by=["-population", "name"],
    page=1,
    per_page=5,
    visible_columns=["name", "population"],
    extra_data={"filter": "active", "theme": "light"},
)

print(f"  Original config: {original.name}")
print(f"    order_by: {original.order_by}")
print(f"    per_page: {original.per_page}")

saved_json = original.to_json()
shared_encoded = original.to_base64()

print(f"  Saved as JSON: {len(saved_json)} chars")
print(f"  Shared as Base64: {len(shared_encoded)} chars")

loaded = TableViewConfig.from_json(saved_json)
decoded = TableViewConfig.from_base64(shared_encoded)

print(f"  Loaded from JSON: {loaded.name}")
print(f"  Decoded from Base64: {decoded.name}")

assert loaded.name == original.name, "Full cycle failed"
assert loaded.order_by == original.order_by, "Full cycle failed"
assert decoded.order_by == original.order_by, "Full cycle failed"

table_final = SimpleTable(MEMORY_DATA)
loaded.apply_to_table(table_final)

print(f"  Applied to table: order_by={list(table_final.order_by)}")
assert list(table_final.order_by) == ["-population", "name"], "Full cycle failed"
print("  ✓ Full cycle PASSED")


print("\n" + "=" * 60)
print("ALL TESTS PASSED!")
print("=" * 60)
