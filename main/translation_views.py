"""
Translation API views for CGA Backend
Provides REST endpoints for translating content
"""
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import json
from main.translation_api import translation_service


@method_decorator(csrf_exempt, name='dispatch')
class TranslateTextView(View):
    """
    API endpoint to translate text
    
    POST /api/translate/
    {
        "text": "Bonjour le monde",
        "source": "fr",
        "target": "en"
    }
    
    Response:
    {
        "success": true,
        "original": "Bonjour le monde",
        "translated": "Hello world",
        "source": "fr",
        "target": "en"
    }
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            text = data.get('text', '')
            source_lang = data.get('source', 'fr')
            target_lang = data.get('target', 'en')
            
            if not text:
                return JsonResponse({
                    'success': False,
                    'error': 'Text is required'
                }, status=400)
            
            translated_text = translation_service.translate(
                text,
                source_lang,
                target_lang
            )
            
            return JsonResponse({
                'success': True,
                'original': text,
                'translated': translated_text,
                'source': source_lang,
                'target': target_lang
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class TranslateBatchView(View):
    """
    API endpoint to translate multiple texts at once
    
    POST /api/translate/batch/
    {
        "texts": ["Bonjour", "Au revoir", "Merci"],
        "source": "fr",
        "target": "en"
    }
    
    Response:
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
    """
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            
            texts = data.get('texts', [])
            source_lang = data.get('source', 'fr')
            target_lang = data.get('target', 'en')
            
            if not texts or not isinstance(texts, list):
                return JsonResponse({
                    'success': False,
                    'error': 'Texts array is required'
                }, status=400)
            
            results = []
            for text in texts:
                translated = translation_service.translate(
                    text,
                    source_lang,
                    target_lang
                )
                results.append({
                    'original': text,
                    'translated': translated
                })
            
            return JsonResponse({
                'success': True,
                'results': results,
                'source': source_lang,
                'target': target_lang
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)


class SupportedLanguagesView(View):
    """
    Get list of supported languages
    
    GET /api/translate/languages/
    """
    
    def get(self, request):
        languages = translation_service.get_supported_languages()
        return JsonResponse({
            'success': True,
            'languages': languages
        })
