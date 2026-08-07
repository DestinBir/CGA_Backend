from django.urls import path

from . import views

app_name = 'inventory'

urlpatterns = [
    path('', views.InventoryItemListView.as_view(), name='list'),
    path('new/', views.InventoryItemCreateView.as_view(), name='create'),
    path('<int:pk>/', views.InventoryItemDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.InventoryItemUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.InventoryItemDeleteView.as_view(), name='delete'),
    path('movements/', views.StockMovementListView.as_view(), name='movements'),
    path('movements/new/', views.StockMovementCreateView.as_view(), name='movement_create'),
]
