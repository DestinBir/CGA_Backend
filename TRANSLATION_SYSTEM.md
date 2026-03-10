# Système de Traduction CGA - Documentation

## Vue d'ensemble

Le site CGA utilise maintenant un **système de traduction bilingue (FR/EN)** basé sur:
1. **API LibreTranslate** pour les traductions automatiques
2. **Conditionnels Django** dans les templates pour afficher le contenu selon la langue
3. **Champs bilingues** dans les modèles (ex: `name_fr` / `name_en`)

## Comment ça fonctionne

### 1. Changement de langue

Le visiteur clique sur le bouton 🌐 dans la navbar:
- **JavaScript** (`static/js/main.js`) envoie une requête à `/api/set-language/`
- **Backend** (`website/language_views.py`) stocke la langue dans:
  - Cookie (valide 1 an)
  - Session
- La page se recharge automatiquement
- Le **context processor** (`main/context_processors.py`) détecte la langue et la met dans `LANGUAGE_CODE`

### 2. Affichage du contenu

#### Dans les templates:
```django
{% if LANGUAGE_CODE == 'fr' %}
    Texte en français
{% else %}
    Text in English
{% endif %}
```

#### Pour les modèles avec champs bilingues:
```django
{% if LANGUAGE_CODE == 'fr' %}
    {{ service.name_fr }}
{% else %}
    {{ service.name_en }}
{% endif %}
```

### 3. Traduction automatique

Pour traduire automatiquement le contenu français vers l'anglais:

```bash
python manage.py auto_translate
```

Options disponibles:
```bash
# Traduire seulement un app spécifique
python manage.py auto_translate --app=services

# Traduire seulement un modèle
python manage.py auto_translate --model=Service

# Forcer la retraduction même si le champ EN existe
python manage.py auto_translate --force

# Mode test (sans écrire dans la base)
python manage.py auto_translate --dry-run
```

## Structure des fichiers

### Backend
- `main/context_processors.py` - Fournit LANGUAGE_CODE aux templates
- `main/translation_api.py` - Service de traduction LibreTranslate
- `website/language_views.py` - API pour changer la langue
- `main/management/commands/auto_translate.py` - Commande de traduction automatique

### Frontend
- `static/js/main.js` - Fonction `switchLanguage()` pour changer la langue
- `templates/components/navbar.html` - Bouton de sélection de langue

### Modèles avec champs bilingues
- `website.models` - HomePage, Testimonial, TeamMember
- `services.models` - Service, ServiceFeature

## API Endpoints

### POST /api/set-language/
Change la langue de l'utilisateur

**Request:**
```json
{
  "language": "en"  // ou "fr"
}
```

**Response:**
```json
{
  "success": true,
  "language": "en",
  "message": "Language set to EN"
}
```

### GET /api/translate/languages/
Retourne les langues supportées

**Response:**
```json
{
  "languages": ["fr", "en"]
}
```

## Ajouter une nouvelle langue

1. Ajouter la langue dans `website/language_views.py`:
```python
SUPPORTED_LANGUAGES = ['fr', 'en', 'es']  # Ajouter 'es' pour espagnol
```

2. Créer les champs dans les modèles:
```python
class Service(models.Model):
    name_fr = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200)
    name_es = models.CharField(max_length=200)  # Nouveau
```

3. Créer et appliquer la migration:
```bash
python manage.py makemigrations
python manage.py migrate
```

4. Traduire le contenu:
```bash
python manage.py auto_translate --target=es
```

5. Mettre à jour les templates:
```django
{% if LANGUAGE_CODE == 'es' %}
    {{ service.name_es }}
{% elif LANGUAGE_CODE == 'en' %}
    {{ service.name_en }}
{% else %}
    {{ service.name_fr }}
{% endif %}
```

## Limites et notes

- **LibreTranslate** est gratuit mais a des limites de taux (rate limits)
- Les traductions automatiques peuvent nécessiter des corrections manuelles
- Par défaut, le site est en français
- Les cookies de langue durent 1 an
- Le JavaScript nécessite que l'utilisateur ait activé les cookies

## Dépannage

**Le bouton de langue n'apparaît pas:**
- Vérifier que `static/js/main.js` est chargé
- Exécuter `python manage.py collectstatic`

**La langue ne change pas:**
- Vérifier les cookies du navigateur
- Vider le cache (Ctrl+Shift+R)
- Vérifier la console JavaScript (F12)

**Traductions manquantes:**
- Exécuter `python manage.py auto_translate`
- Ou éditer manuellement via l'admin Django

## Tests

Pour tester le système:
```bash
./test_language_switcher.sh
```

Ou manuellement:
1. Ouvrir http://127.0.0.1:8000/
2. Cliquer sur le bouton 🌐
3. Sélectionner une langue
4. Vérifier que le contenu change
