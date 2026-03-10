# Translation API Documentation

## Overview

Django translations have been removed from the CGA Backend project and replaced with a free, open-source translation API using **LibreTranslate**.

## Changes Made

### Removed
- Django i18n middleware (`LocaleMiddleware`)
- Django translation utilities (`gettext_lazy`, `activate`, etc.)
- Translation files and directories (`locale/`, `*.po`, `*.mo` files)
- Translation helper scripts (`translations_helper.py`, `additional_translations.py`, etc.)
- Language cookie settings
- Language context processor
- All `_()` translation markers in models, views, and forms

### Added
- **LibreTranslate API integration** (`main/translation_api.py`)
- REST API endpoints for translation (`main/translation_views.py`)
- Translation service with caching
- Batch translation support

## Translation API Usage

### Endpoints

#### 1. Translate Single Text
**Endpoint:** `POST /api/translate/`

**Request:**
```json
{
    "text": "Bonjour le monde",
    "source": "fr",
    "target": "en"
}
```

**Response:**
```json
{
    "success": true,
    "original": "Bonjour le monde",
    "translated": "Hello world",
    "source": "fr",
    "target": "en"
}
```

#### 2. Translate Multiple Texts
**Endpoint:** `POST /api/translate/batch/`

**Request:**
```json
{
    "texts": ["Bonjour", "Au revoir", "Merci"],
    "source": "fr",
    "target": "en"
}
```

**Response:**
```json
{
    "success": true,
    "results": [
        {"original": "Bonjour", "translated": "Hello"},
        {"original": "Au revoir", "translated": "Goodbye"},
        {"original": "Merci", "translated": "Thank you"}
    ],
    "source": "fr",
    "target": "en"
}
```

#### 3. Get Supported Languages
**Endpoint:** `GET /api/translate/languages/`

**Response:**
```json
{
    "success": true,
    "languages": ["en", "fr", "es", "de", "it", "pt", "nl", "ru", "ar", "zh", "ja", "ko"]
}
```

## Python Usage

### Direct Translation
```python
from main.translation_api import translate_text

# Translate text
translated = translate_text("Bonjour le monde", "fr", "en")
# Returns: "Hello world"
```

### Model Field Translation
```python
from main.translation_api import translate_model_field

# Get translated field from model
service_name = translate_model_field(service, 'name_fr', 'name_en', language='en')
```

### Batch Translation
```python
from main.translation_api import translation_service

texts = ["Bonjour", "Au revoir", "Merci"]
translated_texts = translation_service.translate_batch(texts, "fr", "en")
```

## Features

### Caching
- Uses `@lru_cache` for in-memory caching of translations
- Reduces API calls for frequently translated texts
- Cache key format: `{source_lang}:{target_lang}:{text}`

### Error Handling
- Returns original text if translation fails
- Handles network errors gracefully
- Timeout protection (10 seconds)

### Supported Languages
- English (en)
- French (fr)
- Spanish (es)
- German (de)
- Italian (it)
- Portuguese (pt)
- Dutch (nl)
- Russian (ru)
- Arabic (ar)
- Chinese (zh)
- Japanese (ja)
- Korean (ko)

## LibreTranslate

LibreTranslate is a free and open-source machine translation API.

- **Public Instance:** https://libretranslate.com
- **Open Source:** https://github.com/LibreTranslate/LibreTranslate
- **Self-hostable:** Can be deployed on your own infrastructure
- **No API Key Required:** Free public instance available
- **Privacy-focused:** No tracking, no data collection

### Self-Hosting (Optional)

For production use, consider hosting your own LibreTranslate instance:

```bash
# Using Docker
docker run -ti --rm -p 5000:5000 libretranslate/libretranslate

# Then update the API URL in translation_api.py:
translation_service = TranslationService(api_url="http://your-server:5000/translate")
```

## Migration Notes

### Database Fields
- Model fields with `_fr` and `_en` suffixes remain unchanged
- These fields still hold French and English content
- Use `translate_model_field()` helper to get translated values when needed

### Templates
- Update templates to use translated field names directly (e.g., `service.name_fr`)
- Or implement a template filter/tag for dynamic translation

### Frontend Integration
- Use JavaScript `fetch()` or `axios` to call translation API endpoints
- Implement client-side caching to minimize API calls
- Consider loading translations on page load and caching in localStorage

## Example: Frontend Usage

```javascript
// Translate text from JavaScript
async function translateText(text, sourceLang = 'fr', targetLang = 'en') {
    const response = await fetch('/api/translate/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            text: text,
            source: sourceLang,
            target: targetLang
        })
    });
    
    const data = await response.json();
    return data.translated;
}

// Usage
const translated = await translateText('Bonjour le monde', 'fr', 'en');
console.log(translated); // "Hello world"
```

## Testing

Test the translation API:

```bash
# Translate single text
curl -X POST http://localhost:8000/api/translate/ \
  -H "Content-Type: application/json" \
  -d '{"text": "Bonjour", "source": "fr", "target": "en"}'

# Get supported languages
curl http://localhost:8000/api/translate/languages/
```

## Benefits

1. **No Static Files:** No need to maintain `.po` and `.mo` files
2. **Dynamic Translation:** Translate any text on-the-fly
3. **Multiple Languages:** Support for 12+ languages
4. **Free & Open Source:** No licensing costs
5. **Easy to Extend:** Simple Python API for custom integrations
6. **Caching:** Built-in caching for performance
7. **Self-hostable:** Can deploy your own instance for better control

## Future Enhancements

- Implement frontend translation widget
- Add translation memory
- Cache translations in database for faster access
- Implement admin interface for translation management
- Add support for more languages
- Implement context-aware translations
