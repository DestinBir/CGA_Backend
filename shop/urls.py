from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (ProductTypeViewSet, ProductViewSet, PromoCodeViewSet,
                    CartViewSet, MessageViewSet, NotificationViewSet)

router = DefaultRouter()
router.register(r'product-types', ProductTypeViewSet)
router.register(r'products', ProductViewSet)
router.register(r'promo-codes', PromoCodeViewSet)
router.register(r'carts', CartViewSet)
router.register(r'messages', MessageViewSet)
router.register(r'notifications', NotificationViewSet, basename='notification')

urlpatterns = [
    path('', include(router.urls)),
]