.. _table-view-config:

============================
Table View Configuration
============================

django-tables2 now supports saving and restoring table views, including column visibility, sorting, and pagination. This feature allows users to:

- Save current table state as named views
- Restore views after page refresh
- Share table configurations via URLs
- Set default views for authenticated users

Overview
--------

The view configuration system consists of several components:

1. **TableViewConfig**: A dataclass that stores table configuration (sorting, pagination, column visibility)
2. **TableViewMixin**: A mixin for class-based views to automatically apply view configurations
3. **Share URL Functions**: Functions to generate and decode shareable URLs

TableViewConfig
----------------

The `TableViewConfig` class is the core data structure for storing table view configurations.

.. autoclass:: django_tables2.views_config.TableViewConfig
   :members:

Example usage:

.. code-block:: python

    from django_tables2 import TableViewConfig

    # Create a new config
    config = TableViewConfig(
        name="My View",
        order_by=["-name", "population"],
        page=2,
        per_page=10,
        visible_columns=["name", "population"],
    )

    # Convert to dictionary
    data = config.to_dict()

    # Convert to JSON
    json_str = config.to_json()

    # Convert to base64 for URL sharing
    encoded = config.to_base64()

    # Create from table instance
    from myapp.tables import MyTable
    table = MyTable(MyModel.objects.all())
    config = TableViewConfig.from_table(table, name="Current View")

TableViewMixin
--------------

The `TableViewMixin` can be used with class-based views to automatically apply view configurations from URL parameters.

.. autoclass:: django_tables2.views_config.TableViewMixin
   :members:

Example usage:

.. code-block:: python

    from django_tables2 import TableViewMixin, SingleTableView
    from .tables import PersonTable
    from .models import Person

    class PersonListView(TableViewMixin, SingleTableView):
        table_class = PersonTable
        queryset = Person.objects.all()
        template_name = "person_list.html"

This view will automatically:

1. Check for encoded view configurations in the `v` URL parameter
2. Check for standard query parameters (`sort`, `page`, `per_page`, `cols`, `hidden`)
3. Apply the configuration to the table

Share URLs
----------

You can generate shareable URLs that encode the current table state.

.. autofunction:: django_tables2.views_config.generate_share_url

.. autofunction:: django_tables2.views_config.generate_encoded_share_url

.. autofunction:: django_tables2.views_config.decode_share_url

Example usage:

.. code-block:: python

    from django_tables2 import (
        generate_share_url,
        generate_encoded_share_url,
        decode_share_url,
    )

    # In a view:
    def my_view(request):
        table = MyTable(MyModel.objects.all())
        RequestConfig(request).configure(table)

        # Generate standard share URL
        share_url = generate_share_url(request, table)

        # Generate shorter encoded URL (excludes page by default)
        encoded_url = generate_encoded_share_url(request, table, include_page=False)

        return render(request, "template.html", {
            "table": table,
            "share_url": share_url,
            "encoded_share_url": encoded_url,
        })

    # Decoding a share URL:
    def load_shared_view(request):
        encoded = request.GET.get("v")
        if encoded:
            config = decode_share_url({"v": encoded})
            if config:
                # Use the config
                pass

URL Parameters
--------------

The system supports two ways of passing configuration via URL:

1. **Standard Parameters** (human-readable):
   - `sort`: Comma-separated list of column names (prefix with `-` for descending)
   - `page`: Current page number
   - `per_page`: Number of items per page
   - `cols`: Comma-separated list of visible columns
   - `hidden`: Comma-separated list of hidden columns

   Example: ``/people/?sort=-name&page=2&per_page=10&cols=name,country``

2. **Encoded Parameter** (compact):
   - `v`: Base64-encoded JSON configuration

   Example: ``/people/?v=eyJuYW1lIjoiVGVzdCJ9``

Column Visibility
-----------------

Columns can be shown or hidden using the `visible_columns` and `hidden_columns` properties of `TableViewConfig`. When applied to a table:

- If `visible_columns` is set, only those columns will be visible
- If `hidden_columns` is set, those columns will be hidden (can be used with or without `visible_columns`)

Example:

.. code-block:: python

    # Show only name and country columns
    config = TableViewConfig(visible_columns=["name", "country"])
    config.apply_to_table(table)

    # Hide specific columns
    config = TableViewConfig(hidden_columns=["id", "created_at"])
    config.apply_to_table(table)

Persisting Views to Database
----------------------------

To save views persistently (e.g., in a database), you can create a model like this:

.. code-block:: python

    from django.db import models
    from django.contrib.auth import get_user_model

    User = get_user_model()

    class SavedTableView(models.Model):
        name = models.CharField(max_length=255)
        table_identifier = models.CharField(max_length=512)  # e.g., "myapp.tables.PersonTable"
        config_data = models.TextField()  # JSON string of TableViewConfig
        user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
        is_public = models.BooleanField(default=False)
        is_default = models.BooleanField(default=False)
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        class Meta:
            unique_together = ["name", "table_identifier", "user"]
            ordering = ["-updated_at"]

        def save(self, *args, **kwargs):
            # Ensure only one default view per user per table
            if self.is_default and self.user:
                SavedTableView.objects.filter(
                    user=self.user,
                    table_identifier=self.table_identifier,
                    is_default=True,
                ).exclude(pk=self.pk).update(is_default=False)
            super().save(*args, **kwargs)

You can then create API views to save and load these views:

.. code-block:: python

    import json
    from django.http import JsonResponse
    from django.views.decorators.http import require_http_methods
    from django.contrib.auth.decorators import login_required
    from django_tables2 import TableViewConfig

    @login_required
    @require_http_methods(["POST"])
    def save_view(request):
        data = json.loads(request.body)
        name = data.get("name")
        table_identifier = data.get("table_identifier")
        config_data = data.get("config_data", {})

        config = TableViewConfig(
            name=name,
            order_by=config_data.get("order_by", []),
            page=config_data.get("page", 1),
            per_page=config_data.get("per_page", 25),
            visible_columns=config_data.get("visible_columns", []),
            hidden_columns=config_data.get("hidden_columns", []),
            extra_data=config_data.get("extra_data", {}),
        )

        view, created = SavedTableView.objects.update_or_create(
            name=name,
            table_identifier=table_identifier,
            user=request.user,
            defaults={
                "config_data": config.to_json(),
                "is_public": data.get("is_public", False),
                "is_default": data.get("is_default", False),
            }
        )

        return JsonResponse({"success": True, "view_id": view.id})

Template Integration
--------------------

Here's an example of how to integrate view management into your templates:

.. code-block:: html+django

    <!-- Column visibility toggles -->
    <div class="column-controls">
        {% for col in table.columns.iterall %}
            <label>
                <input type="checkbox"
                       class="column-toggle"
                       data-column="{{ col.name }}"
                       {% if col.visible %}checked{% endif %}>
                {{ col.header }}
            </label>
        {% endfor %}
    </div>

    <!-- Save view form -->
    <div class="save-view">
        <input type="text" id="view-name" placeholder="View name">
        <label>
            <input type="checkbox" id="is-public"> Public
        </label>
        <label>
            <input type="checkbox" id="is-default"> Default
        </label>
        <button id="save-view">Save View</button>
    </div>

    <!-- Share URLs -->
    <div class="share-urls">
        <p>Share this view:</p>
        <input type="text" value="{{ share_url }}" readonly>
        <button class="copy-btn">Copy</button>

        <p>Short encoded URL:</p>
        <input type="text" value="{{ encoded_share_url }}" readonly>
        <button class="copy-btn">Copy</button>
    </div>

For a complete working example, see the `example` directory in the django-tables2 repository.

Example Application
-------------------

The django-tables2 example application includes a complete implementation of view configuration. To use it:

1. Run the migrations to create the `SavedTableView` model
2. Visit `/view-config-example/` to see the demo

The example demonstrates:
- Column visibility toggling
- Saving views with names
- Loading saved views
- Setting default views
- Generating share URLs
- Deleting views

Complete Working Example
------------------------

Here's a complete, minimal implementation you can add to your project:

**models.py:**

.. code-block:: python

    from django.db import models
    from django.contrib.auth import get_user_model

    User = get_user_model()

    class SavedTableView(models.Model):
        name = models.CharField(max_length=255)
        table_identifier = models.CharField(max_length=512)
        config_data = models.TextField()
        user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
        is_public = models.BooleanField(default=False)
        is_default = models.BooleanField(default=False)
        created_at = models.DateTimeField(auto_now_add=True)
        updated_at = models.DateTimeField(auto_now=True)

        class Meta:
            unique_together = ["name", "table_identifier", "user"]
            ordering = ["-updated_at"]

**views.py:**

.. code-block:: python

    from django_tables2 import TableViewMixin, SingleTableView, TableViewConfig
    from django_tables2.views_config import generate_share_url, generate_encoded_share_url
    from .models import Person, SavedTableView
    from .tables import PersonTable

    class PersonTableView(TableViewMixin, SingleTableView):
        table_class = PersonTable
        queryset = Person.objects.all()
        template_name = "person_list.html"

        def get_context_data(self, **kwargs):
            context = super().get_context_data(**kwargs)
            table = context.get("table")

            if table:
                context["share_url"] = generate_share_url(self.request, table)
                context["encoded_share_url"] = generate_encoded_share_url(
                    self.request, table, include_page=False
                )

            # Load saved views for this table
            table_identifier = self.get_table_identifier()
            if self.request.user.is_authenticated:
                context["saved_views"] = SavedTableView.objects.filter(
                    models.Q(user=self.request.user) | models.Q(is_public=True),
                    table_identifier=table_identifier,
                ).order_by("name")
            else:
                context["saved_views"] = SavedTableView.objects.filter(
                    is_public=True,
                    table_identifier=table_identifier,
                ).order_by("name")

            return context

**urls.py:**

.. code-block:: python

    from django.urls import path
    from .views import PersonTableView, save_table_view, delete_table_view, load_table_view

    urlpatterns = [
        path("people/", PersonTableView.as_view(), name="person_list"),
        path("views/save/", save_table_view, name="save_table_view"),
        path("views/load/<int:view_id>/", load_table_view, name="load_table_view"),
        path("views/delete/<int:view_id>/", delete_table_view, name="delete_table_view"),
    ]

For the complete implementation including API views and template JavaScript, refer to the example application in the django-tables2 repository.
