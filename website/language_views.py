"""
Language switching views for CGA website
"""
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator


@method_decorator(csrf_exempt, name='dispatch')
class SetLanguageView(View):
    """
    API endpoint to set language preference
    
    POST /api/set-language/
    {
        "language": "fr" or "en"
    }
    """
    
    def post(self, request):
        import json
        
        try:
            data = json.loads(request.body)
            language = data.get('language', 'fr')
            
            # Validate language
            if language not in ['fr', 'en']:
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid language. Must be "fr" or "en"'
                }, status=400)
            
            # Create response
            response = JsonResponse({
                'success': True,
                'language': language,
                'message': f'Language set to {language.upper()}'
            })
            
            # Set cookie for language preference (1 year expiry)
            response.set_cookie(
                'siteLanguage',
                language,
                max_age=365 * 24 * 60 * 60,  # 1 year
                httponly=False,  # Allow JavaScript to read it
                samesite='Lax'
            )
            
            # Also set in session
            request.session['language'] = language
            
            return response
            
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
    
    def get(self, request):
        """Get current language preference"""
        language = request.COOKIES.get('siteLanguage', 'fr')
        return JsonResponse({
            'success': True,
            'language': language
        })
