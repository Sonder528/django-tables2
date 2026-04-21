from django.contrib import admin

from .models import Continent, Country, SavedTableView


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_per_page = 20

    list_display = ("name", "continent")


admin.site.register(Continent)


@admin.register(SavedTableView)
class SavedTableViewAdmin(admin.ModelAdmin):
    list_per_page = 20
    list_display = ("name", "table_identifier", "user", "is_public", "is_default", "updated_at")
    list_filter = ("is_public", "is_default", "table_identifier")
    search_fields = ("name", "table_identifier")
    readonly_fields = ("created_at", "updated_at")
