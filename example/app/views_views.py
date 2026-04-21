import json

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods
from django_filters.views import FilterView

from django_tables2 import SingleTableMixin, SingleTableView
from django_tables2.export.views import ExportMixin
from django_tables2.views_config import (
    TableViewConfig,
    TableViewMixin,
    decode_share_url,
    generate_encoded_share_url,
    generate_share_url,
)

from .filters import PersonFilter
from .models import Country, Person, SavedTableView
from .tables import PersonTable, ThemedCountryTable


class ViewConfigEnabledTableView(TableViewMixin, SingleTableView):
    table_class = ThemedCountryTable
    queryset = Country.objects.all()
    template_name = "view_config_example.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        table = context.get("table")
        if table:
            context["share_url"] = generate_share_url(self.request, table)
            context["encoded_share_url"] = generate_encoded_share_url(self.request, table, include_page=False)

        context["saved_views"] = self._get_saved_views()
        context["table_identifier"] = self.get_table_identifier()

        if self.request.user.is_authenticated:
            context["user_default_view"] = self._get_user_default_view()

        return context

    def _get_saved_views(self):
        if not self.request.user.is_authenticated:
            return SavedTableView.objects.filter(
                table_identifier=self.get_table_identifier(),
                is_public=True,
            ).order_by("name")

        return SavedTableView.objects.filter(
            Q(table_identifier=self.get_table_identifier())
            & (Q(user=self.request.user) | Q(is_public=True))
        ).order_by("name")

    def _get_user_default_view(self):
        if not self.request.user.is_authenticated:
            return None

        try:
            return SavedTableView.objects.get(
                table_identifier=self.get_table_identifier(),
                user=self.request.user,
                is_default=True,
            )
        except SavedTableView.DoesNotExist:
            return None


class ViewConfigFilteredView(TableViewMixin, ExportMixin, SingleTableMixin, FilterView):
    table_class = PersonTable
    model = Person
    template_name = "view_config_filtered_example.html"

    filterset_class = PersonFilter
    export_formats = ("csv", "xls")

    def get_queryset(self):
        return super().get_queryset().select_related("country")

    def get_table_kwargs(self):
        return {"template_name": "django_tables2/bootstrap4.html"}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        table = context.get("table")
        if table:
            context["share_url"] = generate_share_url(self.request, table)
            context["encoded_share_url"] = generate_encoded_share_url(self.request, table, include_page=False)

        context["saved_views"] = self._get_saved_views()
        context["table_identifier"] = self.get_table_identifier()

        if self.request.user.is_authenticated:
            context["user_default_view"] = self._get_user_default_view()

        return context

    def _get_saved_views(self):
        if not self.request.user.is_authenticated:
            return SavedTableView.objects.filter(
                table_identifier=self.get_table_identifier(),
                is_public=True,
            ).order_by("name")

        return SavedTableView.objects.filter(
            Q(table_identifier=self.get_table_identifier())
            & (Q(user=self.request.user) | Q(is_public=True))
        ).order_by("name")

    def _get_user_default_view(self):
        if not self.request.user.is_authenticated:
            return None

        try:
            return SavedTableView.objects.get(
                table_identifier=self.get_table_identifier(),
                user=self.request.user,
                is_default=True,
            )
        except SavedTableView.DoesNotExist:
            return None


@login_required
@require_http_methods(["POST"])
def save_table_view(request):
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    name = data.get("name", "").strip()
    table_identifier = data.get("table_identifier", "")
    config_data = data.get("config_data", {})
    is_public = data.get("is_public", False)
    is_default = data.get("is_default", False)

    if not name:
        return JsonResponse({"error": "Name is required"}, status=400)

    if not table_identifier:
        return JsonResponse({"error": "Table identifier is required"}, status=400)

    existing = SavedTableView.objects.filter(
        name=name,
        table_identifier=table_identifier,
        user=request.user,
    ).first()

    config = TableViewConfig(
        name=name,
        order_by=config_data.get("order_by", []),
        page=config_data.get("page", 1),
        per_page=config_data.get("per_page", 25),
        visible_columns=config_data.get("visible_columns", []),
        hidden_columns=config_data.get("hidden_columns", []),
        extra_data=config_data.get("extra_data", {}),
    )

    if existing:
        existing.config_data = config.to_json()
        existing.is_public = is_public
        existing.is_default = is_default
        existing.save()
        return JsonResponse({
            "success": True,
            "message": "View updated successfully",
            "view": {
                "id": existing.id,
                "name": existing.name,
                "is_public": existing.is_public,
                "is_default": existing.is_default,
            }
        })

    view = SavedTableView.objects.create(
        name=name,
        table_identifier=table_identifier,
        config_data=config.to_json(),
        user=request.user,
        is_public=is_public,
        is_default=is_default,
    )

    return JsonResponse({
        "success": True,
        "message": "View saved successfully",
        "view": {
            "id": view.id,
            "name": view.name,
            "is_public": view.is_public,
            "is_default": view.is_default,
        }
    })


@login_required
@require_http_methods(["POST"])
def delete_table_view(request, view_id):
    view = get_object_or_404(SavedTableView, id=view_id, user=request.user)
    view.delete()
    return JsonResponse({"success": True, "message": "View deleted successfully"})


@login_required
@require_http_methods(["POST"])
def set_default_view(request, view_id):
    view = get_object_or_404(SavedTableView, id=view_id, user=request.user)
    view.is_default = True
    view.save()
    return JsonResponse({"success": True, "message": "Default view set successfully"})


def load_table_view(request, view_id):
    view = get_object_or_404(SavedTableView, id=view_id)

    if not view.is_public and view.user != request.user:
        return JsonResponse({"error": "Access denied"}, status=403)

    try:
        config = TableViewConfig.from_json(view.config_data)
        return JsonResponse({
            "success": True,
            "view": {
                "id": view.id,
                "name": view.name,
                "config": config.to_dict(),
                "is_public": view.is_public,
            }
        })
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid view data"}, status=400)


@require_http_methods(["GET"])
def decode_share_view(request):
    encoded = request.GET.get("v", "")
    if not encoded:
        return JsonResponse({"error": "No encoded data provided"}, status=400)

    config = decode_share_url({"v": encoded})
    if not config:
        return JsonResponse({"error": "Invalid encoded data"}, status=400)

    return JsonResponse({
        "success": True,
        "config": config.to_dict(),
    })


def generate_current_view_config(request):
    table_identifier = request.GET.get("table_identifier", "")
    order_by = request.GET.getlist("sort", [])
    page = int(request.GET.get("page", 1))
    per_page = int(request.GET.get("per_page", 25))
    visible_columns_str = request.GET.get("cols", "")
    hidden_columns_str = request.GET.get("hidden", "")

    visible_columns = [c.strip() for c in visible_columns_str.split(",") if c.strip()] if visible_columns_str else []
    hidden_columns = [c.strip() for c in hidden_columns_str.split(",") if c.strip()] if hidden_columns_str else []

    config = TableViewConfig(
        order_by=order_by,
        page=page,
        per_page=per_page,
        visible_columns=visible_columns,
        hidden_columns=hidden_columns,
    )

    return JsonResponse({
        "success": True,
        "config": config.to_dict(),
    })
