from django.urls import path

from . import views

app_name = 'orders'

urlpatterns = [
    path('', views.OrderListView.as_view(), name='list'),
    path('new/', views.OrderCreateView.as_view(), name='create'),
    path('<int:pk>/', views.OrderDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.OrderUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.OrderDeleteView.as_view(), name='delete'),
    path('<int:pk>/add-file/', views.order_add_file, name='add_file'),
    path('<int:pk>/action/<str:action>/', views.order_action, name='action'),
    path('<int:pk>/duplicate/', views.order_duplicate, name='duplicate'),
    path('<int:pk>/create-invoice/', views.order_create_invoice, name='create_invoice'),
    path('<int:pk>/pdf/', views.order_pdf, name='pdf'),
]
