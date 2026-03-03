from rest_framework import serializers
from .models import Order

class OrderSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = Order
        fields = ['id', 'user', 'customer_name', 'customer_email', 'customer_phone', 
                  'description', 'status', 'status_display', 'total_amount', 
                  'created_at', 'updated_at', 'notes']
        read_only_fields = ['id', 'created_at', 'updated_at']