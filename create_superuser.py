#!/usr/bin/env python
"""
Script pour créer un superuser admin pour CGA
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')
django.setup()

from accounts.models import User

# Vérifier si un admin existe déjà
if not User.objects.filter(email='admin@cga.cd').exists():
    User.objects.create_superuser(
        username='admin',
        email='admin@cga.cd',
        password='admin123',
        first_name='Administrateur',
        last_name='CGA',
        phone='+243 123 456 789',
        role='admin',
        is_active=True
    )
    print("✓ Superuser créé avec succès!")
    print("  Username: admin")
    print("  Email: admin@cga.cd")
    print("  Password: admin123")
    print("  Role: admin")
else:
    print("⚠ Un admin existe déjà.")
