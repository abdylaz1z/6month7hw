from rest_framework import viewsets, status, mixins
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.db.models import Avg, Count, Sum, F
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter, SearchFilter
from .models import Tag, Ingredient, Recipe, RecipeIngredient, Favorite, Comment, Rating
from .serializers import (
    TagSerializer, IngredientSerializer,
    RecipeReadSerializer, RecipeWriteSerializer,
    CommentSerializer, RatingSerializer
)
from .permissions import IsAuthorOrStaffOrReadOnly, IsAuthorOrStaff
from .filters import IngredientFilter, RecipeFilter
from .pagination import StandardResultsSetPagination


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [IsAuthorOrStaffOrReadOnly]

    def get_permissions(self):
      
        if self.request.method in ("POST", "PATCH", "PUT", "DELETE"):
            return [IsAuthenticated(),]
        return [AllowAny(),]


class IngredientViewSet(viewsets.ModelViewSet):
    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = IngredientFilter
    permission_classes = [IsAuthorOrStaffOrReadOnly]

    def get_permissions(self):
        if self.request.method in ("POST", "PATCH", "PUT", "DELETE"):
            return [IsAuthenticated(),]
        return [AllowAny(),]


class RecipeViewSet(viewsets.ModelViewSet):
    queryset = Recipe.objects.all().annotate(
        avg_rating=Avg("ratings__value"),
        comments_count=Count("comments", distinct=True),
    ).select_related("author").prefetch_related("tags")
    permission_classes = [IsAuthorOrStaffOrReadOnly]
    filter_backends = [DjangoFilterBackend, OrderingFilter, SearchFilter]
    filterset_class = RecipeFilter
    pagination_class = StandardResultsSetPagination

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return RecipeWriteSerializer
        return RecipeReadSerializer

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def get_queryset(self):
        qs = super().get_queryset()
       
        return qs

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = RecipeReadSerializer(instance, context={"request": request})
        return Response(serializer.data)

    def list(self, request, *args, **kwargs):
     
        return super().list(request, *args, **kwargs)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def favorite(self, request, pk=None):
        recipe = self.get_object()
        fav, created = Favorite.objects.get_or_create(user=request.user, recipe=recipe)
     
        return Response({"status": "favorited"}, status=status.HTTP_200_OK)

    @favorite.mapping.delete
    def unfavorite(self, request, pk=None):
        recipe = self.get_object()
        deleted, _ = Favorite.objects.filter(user=request.user, recipe=recipe).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post", "delete"], permission_classes=[IsAuthenticated], url_path="rating")
    def rating(self, request, pk=None):
        recipe = self.get_object()
        if request.method == "POST":
            serializer = RatingSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            value = serializer.validated_data["value"]
            rating, created = Rating.objects.update_or_create(user=request.user, recipe=recipe, defaults={"value": value})
            return Response({"value": rating.value}, status=status.HTTP_200_OK)
        else:  
            Rating.objects.filter(user=request.user, recipe=recipe).delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get", "post"], permission_classes=[AllowAny])
    def comments(self, request, pk=None):
        recipe = self.get_object()
        if request.method == "GET":
            qs = recipe.comments.select_related("author").all()
            serializer = CommentSerializer(qs, many=True)
            return Response(serializer.data)
        else:  
            if not request.user.is_authenticated:
                return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
            data = request.data.copy()
            data["recipe"] = recipe.id
            serializer = CommentSerializer(data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save(author=request.user, recipe=recipe)
            return Response(serializer.data, status=status.HTTP_201_CREATED)


class CommentViewSet(viewsets.ModelViewSet):
    queryset = Comment.objects.select_related("author", "recipe").all()
    serializer_class = CommentSerializer
    permission_classes = [IsAuthorOrStaffOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated


class ShoppingListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        
        user = request.user
        fav_recipe_ids = user.favorites.values_list("recipe_id", flat=True)
        if not fav_recipe_ids:
            return Response([], status=status.HTTP_200_OK)
        agg = RecipeIngredient.objects.filter(recipe_id__in=fav_recipe_ids).values(
            "ingredient_id", "ingredient__name", "ingredient__unit"
        ).annotate(total_amount=Sum("amount")).order_by("ingredient__name")
        
        result = []
        from decimal import Decimal, ROUND_HALF_UP
        for row in agg:
            amt = Decimal(row["total_amount"] or 0).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            result.append({
                "ingredient_id": row["ingredient_id"],
                "name": row["ingredient__name"],
                "unit": row["ingredient__unit"],
                "total_amount": float(amt)
            })
        return Response(result, status=status.HTTP_200_OK)
