#!/bin/bash

# Script de test du bouton de changement de langue

echo "🔧 Test du Language Switcher CGA"
echo "================================"
echo ""

# Test 1: Vérifier que le serveur répond
echo "✅ Test 1: Vérification du serveur..."
SERVER_CHECK=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/)
if [ "$SERVER_CHECK" = "200" ]; then
    echo "   ✓ Serveur actif et répond correctement"
else
    echo "   ✗ Erreur: Le serveur ne répond pas (code: $SERVER_CHECK)"
    echo "   → Démarrez le serveur avec: python manage.py runserver"
    exit 1
fi
echo ""

# Test 2: Vérifier l'API de changement de langue (Français)
echo "✅ Test 2: API changement vers Français..."
RESPONSE_FR=$(curl -s -X POST http://127.0.0.1:8000/api/set-language/ \
    -H "Content-Type: application/json" \
    -d '{"language": "fr"}')
echo "   Response: $RESPONSE_FR"
if echo "$RESPONSE_FR" | grep -q '"success": true'; then
    echo "   ✓ API fonctionne pour le français"
else
    echo "   ✗ Erreur: L'API ne fonctionne pas correctement"
fi
echo ""

# Test 3: Vérifier l'API de changement de langue (Anglais)
echo "✅ Test 3: API changement vers Anglais..."
RESPONSE_EN=$(curl -s -X POST http://127.0.0.1:8000/api/set-language/ \
    -H "Content-Type: application/json" \
    -d '{"language": "en"}')
echo "   Response: $RESPONSE_EN"
if echo "$RESPONSE_EN" | grep -q '"success": true'; then
    echo "   ✓ API fonctionne pour l'anglais"
else
    echo "   ✗ Erreur: L'API ne fonctionne pas correctement"
fi
echo ""

# Test 4: Vérifier que les boutons sont dans le HTML
echo "✅ Test 4: Vérification des boutons dans la page..."
PAGE_CONTENT=$(curl -s http://127.0.0.1:8000/)
if echo "$PAGE_CONTENT" | grep -q "switchLanguage"; then
    echo "   ✓ Fonction switchLanguage trouvée"
else
    echo "   ✗ Erreur: Fonction switchLanguage non trouvée"
fi

if echo "$PAGE_CONTENT" | grep -q 'id="currentLang"'; then
    echo "   ✓ Élément currentLang trouvé"
else
    echo "   ✗ Erreur: Élément currentLang non trouvé"
fi
echo ""

# Test 5: Vérifier que le fichier JavaScript est chargé
echo "✅ Test 5: Vérification du fichier JavaScript..."
JS_CHECK=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/static/js/main.js)
if [ "$JS_CHECK" = "200" ]; then
    echo "   ✓ Fichier main.js accessible"
else
    echo "   ✗ Erreur: Fichier main.js non accessible (code: $JS_CHECK)"
    echo "   → Exécutez: python manage.py collectstatic"
fi
echo ""

echo "================================"
echo "🎉 Tests terminés!"
echo ""
echo "📝 Comment tester manuellement:"
echo "1. Ouvrez http://127.0.0.1:8000/ dans votre navigateur"
echo "2. Ouvrez la Console (F12 → Console)"
echo "3. Regardez le coin supérieur droit pour le bouton 🌐"
echo "4. Cliquez sur le bouton et sélectionnez une langue"
echo "5. Vous devriez voir:"
echo "   - Un message de notification"
echo "   - La page se recharge automatiquement"
echo "   - La langue change"
echo ""
echo "🔍 Debug dans la console:"
echo "- Vous devriez voir: 'Switching language to: fr' ou 'en'"
echo "- Puis: 'API response: {success: true, ...}'"
echo ""
echo "💡 Si ça ne fonctionne pas:"
echo "1. Videz le cache du navigateur (Ctrl+Shift+R)"
echo "2. Vérifiez la console pour des erreurs JavaScript"
echo "3. Vérifiez que /static/js/main.js est bien chargé"
echo ""
