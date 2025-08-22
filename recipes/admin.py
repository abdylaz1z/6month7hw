from django.contrib import admin
from .models import Tag, Ingredient, Recipe, RecipeIngredient, Favorite, Comment, Rating


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("name",)


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "unit")
    search_fields = ("name",)
    ordering = ("name",)


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 1
    autocomplete_fields = ("ingredient",)


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "author", "time_minutes", "created_at")
    search_fields = ("title", "author__username")
    list_filter = ("tags", "created_at")
    inlines = [RecipeIngredientInline]
    autocomplete_fields = ("author",)
    filter_horizontal = ("tags",)
    ordering = ("-created_at",)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "recipe", "author", "created_at")
    search_fields = ("text", "author__username", "recipe__title")
    list_filter = ("created_at",)
    autocomplete_fields = ("recipe", "author")


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ("id", "recipe", "user", "value")
    search_fields = ("recipe__title", "user__username")
    list_filter = ("value",)
    autocomplete_fields = ("recipe", "user")


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("id", "recipe", "user")
    search_fields = ("recipe__title", "user__username")
    autocomplete_fields = ("recipe", "user")
