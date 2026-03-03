from rest_framework import serializers
from .models import ProductType, Product, PromoCode, Cart, CartItem, Message, Notification

class ProductTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductType
        fields = ['id', 'name', 'slug']

class ProductSerializer(serializers.ModelSerializer):
    type_name = serializers.CharField(source='product_type.name', read_only=True)
    
    class Meta:
        model = Product
        fields = ['id', 'name', 'slug', 'description', 'product_type', 'type_name', 
                  'price', 'stock', 'image', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']

class PromoCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromoCode
        fields = ['id', 'code', 'discount_percentage', 'valid_from', 'valid_to', 
                  'is_active', 'max_uses', 'used_count']
        read_only_fields = ['id', 'used_count']

class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_price = serializers.DecimalField(source='product.price', max_digits=10, decimal_places=2, read_only=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = CartItem
        fields = ['id', 'cart', 'product', 'product_name', 'product_price', 'quantity', 'subtotal']
        read_only_fields = ['id']

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    promo_code_name = serializers.CharField(source='promo_code.code', read_only=True)
    
    class Meta:
        model = Cart
        fields = ['id', 'user', 'session_key', 'promo_code', 'promo_code_name', 
                  'items', 'total', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.username', read_only=True)
    
    class Meta:
        model = Message
        fields = ['id', 'cart', 'sender', 'sender_name', 'content', 'created_at', 'is_read']
        read_only_fields = ['id', 'created_at']

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'user', 'message', 'cart', 'is_read', 'created_at']
        read_only_fields = ['id', 'created_at']