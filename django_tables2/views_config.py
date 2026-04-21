import base64
import json
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import urlencode

from django.core.exceptions import ImproperlyConfigured
from django.utils.http import url_has_allowed_host_and_scheme

from .config import RequestConfig
from .tables import Table


@dataclass
class TableViewConfig:
    name: str = ""
    order_by: list[str] = field(default_factory=list)
    page: int = 1
    per_page: int = 25
    visible_columns: list[str] = field(default_factory=list)
    hidden_columns: list[str] = field(default_factory=list)
    extra_data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "order_by": self.order_by,
            "page": self.page,
            "per_page": self.per_page,
            "visible_columns": self.visible_columns,
            "hidden_columns": self.hidden_columns,
            "extra_data": self.extra_data,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TableViewConfig":
        return cls(
            name=data.get("name", ""),
            order_by=data.get("order_by", []),
            page=data.get("page", 1),
            per_page=data.get("per_page", 25),
            visible_columns=data.get("visible_columns", []),
            hidden_columns=data.get("hidden_columns", []),
            extra_data=data.get("extra_data", {}),
        )

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, json_str: str) -> "TableViewConfig":
        try:
            data = json.loads(json_str)
            return cls.from_dict(data)
        except json.JSONDecodeError:
            return cls()

    def to_base64(self) -> str:
        json_str = self.to_json()
        return base64.urlsafe_b64encode(json_str.encode("utf-8")).decode("utf-8")

    @classmethod
    def from_base64(cls, base64_str: str) -> "TableViewConfig":
        try:
            json_str = base64.urlsafe_b64decode(base64_str.encode("utf-8")).decode("utf-8")
            return cls.from_json(json_str)
        except (base64.binascii.Error, UnicodeDecodeError, json.JSONDecodeError):
            return cls()

    def to_query_params(self, prefix: str = "") -> dict[str, str]:
        params = {}
        if self.order_by:
            params[f"{prefix}sort"] = ",".join(self.order_by)
        if self.page > 1:
            params[f"{prefix}page"] = str(self.page)
        if self.per_page != 25:
            params[f"{prefix}per_page"] = str(self.per_page)
        if self.visible_columns:
            params[f"{prefix}cols"] = ",".join(self.visible_columns)
        if self.hidden_columns:
            params[f"{prefix}hidden"] = ",".join(self.hidden_columns)
        if self.name:
            params[f"{prefix}view"] = self.name
        return params

    @classmethod
    def from_query_params(cls, params: dict[str, Any], prefix: str = "") -> "TableViewConfig":
        order_by_str = params.get(f"{prefix}sort", "")
        order_by = [s.strip() for s in order_by_str.split(",") if s.strip()] if order_by_str else []

        try:
            page = int(params.get(f"{prefix}page", 1))
        except (ValueError, TypeError):
            page = 1

        try:
            per_page = int(params.get(f"{prefix}per_page", 25))
        except (ValueError, TypeError):
            per_page = 25

        visible_columns_str = params.get(f"{prefix}cols", "")
        visible_columns = [c.strip() for c in visible_columns_str.split(",") if c.strip()] if visible_columns_str else []

        hidden_columns_str = params.get(f"{prefix}hidden", "")
        hidden_columns = [c.strip() for c in hidden_columns_str.split(",") if c.strip()] if hidden_columns_str else []

        name = params.get(f"{prefix}view", "")

        return cls(
            name=name,
            order_by=order_by,
            page=page,
            per_page=per_page,
            visible_columns=visible_columns,
            hidden_columns=hidden_columns,
        )

    @classmethod
    def from_table(cls, table: Table, name: str = "") -> "TableViewConfig":
        order_by = list(table.order_by) if table.order_by else []
        page = table.page.number if hasattr(table, "page") and table.page else 1
        per_page = table.paginator.per_page if hasattr(table, "paginator") and table.paginator else 25

        visible_columns = []
        hidden_columns = []
        for col in table.columns.iterall():
            if col.visible:
                visible_columns.append(col.name)
            else:
                hidden_columns.append(col.name)

        return cls(
            name=name,
            order_by=order_by,
            page=page,
            per_page=per_page,
            visible_columns=visible_columns,
            hidden_columns=hidden_columns,
        )

    def apply_to_table(self, table: Table, request=None) -> Table:
        if self.order_by:
            table.order_by = self.order_by

        if self.visible_columns:
            all_columns = set(col.name for col in table.columns.iterall())
            visible_set = set(self.visible_columns)
            for col_name in all_columns:
                if col_name in visible_set:
                    table.columns.show(col_name)
                else:
                    table.columns.hide(col_name)

        if self.hidden_columns:
            for col_name in self.hidden_columns:
                if col_name in table.columns:
                    table.columns.hide(col_name)

        return table


class ViewConfigRequestConfig(RequestConfig):
    def __init__(self, request, paginate=True, view_config: Optional[TableViewConfig] = None):
        super().__init__(request, paginate)
        self.view_config = view_config

    def configure(self, table):
        if self.view_config:
            self.view_config.apply_to_table(table, self.request)
        return super().configure(table)


def generate_share_url(
    request,
    table: Table,
    view_name: str = "",
    include_page: bool = True,
    allowed_hosts: Optional[list[str]] = None,
) -> str:
    config = TableViewConfig.from_table(table, name=view_name)

    if not include_page:
        config.page = 1

    params = config.to_query_params(table.prefix)

    query_string = urlencode(params, doseq=True)

    if request is None:
        return f"?{query_string}" if query_string else ""

    base_url = request.path
    if query_string:
        return f"{base_url}?{query_string}"
    return base_url


def generate_encoded_share_url(
    request,
    table: Table,
    view_name: str = "",
    include_page: bool = True,
) -> str:
    config = TableViewConfig.from_table(table, name=view_name)

    if not include_page:
        config.page = 1

    encoded = config.to_base64()

    params = {"v": encoded}

    query_string = urlencode(params, doseq=True)

    if request is None:
        return f"?{query_string}"

    base_url = request.path
    return f"{base_url}?{query_string}"


def decode_share_url(params: dict[str, Any], param_name: str = "v") -> Optional[TableViewConfig]:
    if param_name not in params:
        return None

    encoded = params[param_name]
    if not encoded:
        return None

    return TableViewConfig.from_base64(encoded)


class TableViewMixin:
    view_config_param: str = "view"
    encoded_view_param: str = "v"

    def get_view_config(self) -> Optional[TableViewConfig]:
        request = self.request

        if self.encoded_view_param in request.GET:
            config = decode_share_url(request.GET, self.encoded_view_param)
            if config:
                return config

        if self.view_config_param in request.GET or "sort" in request.GET or "page" in request.GET:
            return TableViewConfig.from_query_params(request.GET, prefix=getattr(self, "table_prefix", ""))

        return None

    def get_table_identifier(self) -> str:
        if hasattr(self, "table_class") and self.table_class:
            return f"{self.table_class.__module__}.{self.table_class.__name__}"
        return self.__class__.__name__

    def get_table(self, **kwargs):
        table = super().get_table(**kwargs)
        view_config = self.get_view_config()

        if view_config:
            view_config.apply_to_table(table, self.request)

        return table

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["current_view_config"] = self.get_view_config()
        return context
