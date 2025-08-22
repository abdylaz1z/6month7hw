from decimal import Decimal, ROUND_HALF_UP
from rest_framework import serializers
from django.db.models import Avg, Count
from .models import Tag, Ingredient, Recipe, RecipeIngredient, Favorite, Comment, Rating


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name", "slug")


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ("id", "name", "unit")


class RecipeIngredientReadSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="ingredient.id", read_only=True)
    name = serializers.CharField(source="ingredient.name", read_only=True)
    unit = serializers.CharField(source="ingredient.unit", read_only=True)
    amount = serializers.DecimalField(max_digits=8, decimal_places=1)

    class Meta:
        model = RecipeIngredient
        fields = ("id", "name", "unit", "amount")


class RecipeReadSerializer(serializers.ModelSerializer):
    author = serializers.StringRelatedField()  # or nested user serializer
    tags = TagSerializer(many=True, read_only=True)
    ingredients = serializers.SerializerMethodField()
    avg_rating = serializers.SerializerMethodField()
    is_favorited = serializers.SerializerMethodField()
    comments_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Recipe
        fields = (
            "id", "author", "title", "description", "image",
            "tags", "ingredients", "steps", "time_minutes", "created_at",
            "avg_rating", "is_favorited", "comments_count"
        )

    def get_ingredients(self, obj):
        qs = obj.recipe_ingredients.select_related("ingredient").all()
        return RecipeIngredientReadSerializer(qs, many=True).data

    def get_avg_rating(self, obj):
        # annotated in view ideally, fallback to compute
        val = getattr(obj, "avg_rating", None)
        if val is None:
            val = obj.ratings.aggregate(a=Avg("value"))["a"]
        if val is None:
            return None
        return round(float(val), 2)

    def get_is_favorited(self, obj):
        user = self.context.get("request").user
        if user and user.is_authenticated:
            return obj.favorited_by.filter(user=user).exists()
        return False


class RecipeIngredientWriteSerializer(serializers.Serializer):
    id = serializers.IntegerField()  # ingredient id
    amount = serializers.DecimalField(max_digits=8, decimal_places=1, min_value=Decimal("0.1"))

    def validate_amount(self, value):
        q = Decimal("0.1")
        return (Decimal(value).quantize(q, rounding=ROUND_HALF_UP))


class RecipeWriteSerializer(serializers.ModelSerializer):
    tags = serializers.ListField(child=serializers.CharField(), write_only=True)
    ingredients = RecipeIngredientWriteSerializer(many=True, write_only=True)

    class Meta:
        model = Recipe
        fields = ("title", "description", "image", "tags", "ingredients", "steps", "time_minutes")

    def validate_time_minutes(self, value):
        if not (1 <= value <= 600):
            raise serializers.ValidationError("time_minutes must be between 1 and 600")
        return value

    def validate_tags(self, value):
        if not value:
            raise serializers.ValidationError("At least one tag required.")
        return value

    def validate_ingredients(self, value):
        if not value:
            raise serializers.ValidationError("At least one ingredient required.")
        ids = [item["id"] for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Duplicate ingredients are not allowed.")
        return value

    def create(self, validated_data):
        tags_slugs = validated_data.pop("tags")
        ingredients_data = validated_data.pop("ingredients")
        user = self.context["request"].user
        recipe = Recipe.objects.create(author=user, **validated_data)
        # attach tags by slug or name
        tags = Tag.objects.filter(slug__in=tags_slugs) | Tag.objects.filter(name__in=tags_slugs)
        if tags.count() != len(tags_slugs):
            missing = set(tags_slugs) - set(list(tags.values_list("slug", flat=True))) - set(list(tags.values_list("name", flat=True)))
            raise serializers.ValidationError({"tags": f"Some tags not found: {missing}"})
        recipe.tags.set(tags)
        # create RecipeIngredient rows
        for item in ingredients_data:
            recipe.recipe_ingredients.create(ingredient_id=item["id"], amount=item["amount"])
        return recipe

    def update(self, instance, validated_data):
        # allow partial update of main fields, but for tags/ingredients replace if provided
        tags_slugs = validated_data.pop("tags", None)
        ingredients_data = validated_data.pop("ingredients", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if tags_slugs is not None:
            tags = Tag.objects.filter(slug__in=tags_slugs) | Tag.objects.filter(name__in=tags_slugs)
            if tags.count() != len(tags_slugs):
                missing = set(tags_slugs) - set(list(tags.values_list("slug", flat=True))) - set(list(tags.values_list("name", flat=True)))
                raise serializers.ValidationError({"tags": f"Some tags not found: {missing}"})
            instance.tags.set(tags)
        if ingredients_data is not None:
            instance.recipe_ingredients.all().delete()
            for item in ingredients_data:
                instance.recipe_ingredients.create(ingredient_id=item["id"], amount=item["amount"])
        return instance


class CommentSerializer(serializers.ModelSerializer):
    author = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "recipe", "author", "text", "created_at", "updated_at")
        read_only_fields = ("id", "recipe", "author", "created_at", "updated_at")

    def validate_text(self, v):
        v = v.strip()
        if not v:
            raise serializers.ValidationError("Comment text cannot be empty.")
        if len(v) > 2000:
            raise serializers.ValidationError("Comment is too long (max 2000 chars).")
        return v


class FavoriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Favorite
        fields = ("user", "recipe")
        read_only_fields = ("user", "recipe")


class RatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rating
        fields = ("id", "recipe", "value")
        read_only_fields = ("id", "recipe")

    def validate_value(self, v):
        if not (1 <= v <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return v
