import django_filters
from django.db.models import Q
from .models import Recipe, Ingredient


class IngredientFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        model = Ingredient
        fields = ["search"]

    def filter_search(self, queryset, name, value):
        return queryset.filter(name__istartswith=value)


class RecipeFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(field_name="title", lookup_expr="icontains")
    author = django_filters.NumberFilter(field_name="author__id")
    favorited = django_filters.NumberFilter(method="filter_favorited")
    ordering = django_filters.OrderingFilter(fields=(("time_minutes", "time_minutes"), ("created_at", "created_at")))

    class Meta:
        model = Recipe
        fields = ["search", "author", "favorited"]

    def filter_favorited(self, queryset, name, value):

        user = getattr(self.request, "user", None)
        if not user or not user.is_authenticated:
            return queryset.none()
        if str(value) in ("1", "true", "True"):
            return queryset.filter(favorited_by__user=user)
        return queryset
