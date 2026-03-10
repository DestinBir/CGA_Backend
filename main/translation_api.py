"""
Translation API utility using LibreTranslate (free and open-source)
"""
import requests
from typing import Optional
from functools import lru_cache


class TranslationService:
    """
    Free translation service using LibreTranslate API
    Public instance: https://libretranslate.com
    """
    
    def __init__(self, api_url: str = "https://libretranslate.com/translate"):
        self.api_url = api_url
        self.cache = {}
    
    @lru_cache(maxsize=1000)
    def translate(self, text: str, source_lang: str = "fr", target_lang: str = "en") -> Optional[str]:
        """
        Translate text from source language to target language
        
        Args:
            text: Text to translate
            source_lang: Source language code (default: 'fr')
            target_lang: Target language code (default: 'en')
            
        Returns:
            Translated text or None if translation fails
        """
        if not text or not text.strip():
            return text
        
        # Create a cache key
        cache_key = f"{source_lang}:{target_lang}:{text}"
        
        # Check cache first
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        try:
            payload = {
                "q": text,
                "source": source_lang,
                "target": target_lang,
                "format": "text"
            }
            
            response = requests.post(
                self.api_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                translated_text = result.get("translatedText", text)
                
                # Cache the result
                self.cache[cache_key] = translated_text
                
                return translated_text
            else:
                print(f"Translation API error: {response.status_code}")
                return text  # Return original text if translation fails
                
        except requests.exceptions.RequestException as e:
            print(f"Translation request failed: {e}")
            return text  # Return original text if request fails
        except Exception as e:
            print(f"Translation error: {e}")
            return text
    
    def translate_batch(self, texts: list, source_lang: str = "fr", target_lang: str = "en") -> list:
        """
        Translate multiple texts
        
        Args:
            texts: List of texts to translate
            source_lang: Source language code
            target_lang: Target language code
            
        Returns:
            List of translated texts
        """
        return [self.translate(text, source_lang, target_lang) for text in texts]
    
    def get_supported_languages(self) -> list:
        """
        Get list of supported languages
        """
        return ["en", "fr", "es", "de", "it", "pt", "nl", "ru", "ar", "zh", "ja", "ko"]


# Global translation service instance
translation_service = TranslationService()


def translate_text(text: str, source_lang: str = "fr", target_lang: str = "en") -> str:
    """
    Convenience function to translate text
    
    Usage:
        from main.translation_api import translate_text
        
        translated = translate_text("Bonjour le monde", "fr", "en")
        # Returns: "Hello world"
    """
    return translation_service.translate(text, source_lang, target_lang)


def translate_model_field(obj, field_fr: str, field_en: str = None, language: str = "fr") -> str:
    """
    Get translated field from model object
    If target language field doesn't exist, translate on-the-fly
    
    Args:
        obj: Model object
        field_fr: French field name
        field_en: English field name (optional)
        language: Target language ('fr' or 'en')
    
    Returns:
        Translated field value
    """
    if language == "fr":
        return getattr(obj, field_fr, "")
    
    # If English field exists, use it
    if field_en and hasattr(obj, field_en):
        en_value = getattr(obj, field_en, None)
        if en_value:
            return en_value
    
    # Otherwise, translate on-the-fly
    fr_value = getattr(obj, field_fr, "")
    if fr_value:
        return translation_service.translate(fr_value, "fr", "en")
    
    return ""
