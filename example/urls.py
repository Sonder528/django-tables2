from app.views import (
    ClassBased,
    FilteredPersonListView,
    MultipleTables,
    checkbox,
    country_detail,
    index,
    multiple,
    person_detail,
    template_example,
    tutorial,
)
from app.views_views import (
    ViewConfigEnabledTableView,
    ViewConfigFilteredView,
    decode_share_view,
    delete_table_view,
    generate_current_view_config,
    load_table_view,
    save_table_view,
    set_default_view,
)
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views import static

urlpatterns = [
    path("", index),
    path("multiple/", multiple, name="multiple"),
    path("class-based/", ClassBased.as_view(), name="singletableview"),
    path("class-based-multiple/", MultipleTables.as_view(), name="multitableview"),
    path("class-based-filtered/", FilteredPersonListView.as_view(), name="filtertableview"),
    path("checkbox/", checkbox, name="checkbox"),
    path("tutorial/", tutorial, name="tutorial"),
    path("template/<str:version>/", template_example, name="template_example"),
    path("admin/doc/", include("django.contrib.admindocs.urls")),
    path("admin/", admin.site.urls),
    path("country/<int:pk>/", country_detail, name="country_detail"),
    path("person/<int:pk>/", person_detail, name="person_detail"),
    path("media/<path>", static.serve, {"document_root": settings.MEDIA_ROOT}),
    path("i18n/", include("django.conf.urls.i18n")),
    path("view-config-example/", ViewConfigEnabledTableView.as_view(), name="view_config_example"),
    path("view-config-filtered/", ViewConfigFilteredView.as_view(), name="view_config_filtered_example"),
    path("views/save/", save_table_view, name="save_table_view"),
    path("views/load/<int:view_id>/", load_table_view, name="load_table_view"),
    path("views/delete/<int:view_id>/", delete_table_view, name="delete_table_view"),
    path("views/default/<int:view_id>/", set_default_view, name="set_default_view"),
    path("views/decode/", decode_share_view, name="decode_share_view"),
    path("views/current-config/", generate_current_view_config, name="generate_current_view_config"),
]

if settings.DEBUG:
    import debug_toolbar

    urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns
