#!/bin/bash

# 🚀 CGA BACKEND - QUICK START SCRIPT
# Ce script démarre l'application Django CGA

echo "=================================================="
echo "  🎯 CGA - Code, Growth, Alive"
echo "  🚀 Démarrage de l'application Django"
echo "=================================================="
echo ""

# Activer l'environnement virtuel
echo "📦 Activation de l'environnement virtuel..."
source venv/bin/activate

# Vérifier les migrations
echo "🔍 Vérification des migrations..."
python manage.py showmigrations

# Démarrer le serveur
echo ""
echo "=================================================="
echo "  ✅ Serveur prêt à démarrer!"
echo "=================================================="
echo ""
echo "📍 URL du site web: http://127.0.0.1:8001/"
echo "📍 URL du dashboard: http://127.0.0.1:8001/dashboard/"
echo "📍 URL de l'admin: http://127.0.0.1:8001/admin/"
echo ""
echo "👤 Compte administrateur:"
echo "   Username: admin"
echo "   Password: admin123"
echo ""
echo "📚 Documentation complète: README.md"
echo ""
echo "=================================================="
echo "  🚀 Démarrage du serveur Django..."
echo "=================================================="
echo ""

# Démarrer le serveur sur le port 8001
python manage.py runserver 8001
