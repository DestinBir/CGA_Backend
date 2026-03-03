from rest_framework import serializers
from .models import Category, Project, Client

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']

class ProjectSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    
    class Meta:
        model = Project
        fields = ['id', 'title', 'description', 'category', 'category_name', 'image', 'url', 'created_at', 'is_featured']
        read_only_fields = ['id', 'created_at']

class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = ['id', 'name', 'logo', 'website', 'order']