"""
Django management command to auto-translate content using LibreTranslate API
"""
from django.core.management.base import BaseCommand
from django.apps import apps
from main.translation_api import TranslationService
import time


class Command(BaseCommand):
    help = 'Auto-translate bilingual fields from French to English'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--app',
            type=str,
            help='Specific app to translate (e.g., services, website)',
        )
        parser.add_argument(
            '--model',
            type=str,
            help='Specific model to translate (e.g., Service, HomePage)',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force translation even if English field is not empty',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be translated without actually translating',
        )
    
    def handle(self, *args, **options):
        translator = TranslationService()
        
        # Define models with bilingual fields
        translatable_models = {
            'website': ['HomePage', 'Testimonial', 'TeamMember'],
            'services': ['Service', 'ServiceFeature'],
            'projects': [],  # Projects don't have bilingual fields yet
        }
        
        # Filter by app if specified
        if options['app']:
            translatable_models = {
                options['app']: translatable_models.get(options['app'], [])
            }
        
        # Filter by model if specified
        if options['model']:
            for app_name in translatable_models:
                if options['model'] in translatable_models[app_name]:
                    translatable_models[app_name] = [options['model']]
                else:
                    translatable_models[app_name] = []
        
        total_translated = 0
        
        for app_name, model_names in translatable_models.items():
            if not model_names:
                continue
            
            self.stdout.write(f"\n📦 Processing app: {app_name}")
            
            for model_name in model_names:
                try:
                    Model = apps.get_model(app_name, model_name)
                except LookupError:
                    self.stdout.write(
                        self.style.WARNING(f"   ⚠ Model {model_name} not found in {app_name}")
                    )
                    continue
                
                self.stdout.write(f"\n   📝 Translating {model_name}...")
                
                # Get all French fields that need translation
                fr_fields = [
                    field.name for field in Model._meta.fields 
                    if field.name.endswith('_fr')
                ]
                
                instances = Model.objects.all()
                translated_count = 0
                
                for instance in instances:
                    updated = False
                    
                    for fr_field in fr_fields:
                        en_field = fr_field.replace('_fr', '_en')
                        
                        # Check if en field exists
                        if not hasattr(instance, en_field):
                            continue
                        
                        fr_value = getattr(instance, fr_field, '')
                        en_value = getattr(instance, en_field, '')
                        
                        # Skip if French value is empty
                        if not fr_value:
                            continue
                        
                        # Skip if English already has value (unless force)
                        if en_value and not options['force']:
                            continue
                        
                        # Translate
                        if options['dry_run']:
                            self.stdout.write(
                                f"      [DRY RUN] Would translate {fr_field}: {fr_value[:50]}..."
                            )
                        else:
                            try:
                                translation = translator.translate(
                                    text=fr_value,
                                    source='fr',
                                    target='en'
                                )
                                
                                setattr(instance, en_field, translation)
                                updated = True
                                
                                self.stdout.write(
                                    f"      ✓ {fr_field}: {fr_value[:30]}... → {translation[:30]}..."
                                )
                                
                                # Small delay to avoid rate limiting
                                time.sleep(0.5)
                                
                            except Exception as e:
                                self.stdout.write(
                                    self.style.ERROR(
                                        f"      ✗ Error translating {fr_field}: {str(e)}"
                                    )
                                )
                    
                    if updated and not options['dry_run']:
                        instance.save()
                        translated_count += 1
                
                if not options['dry_run']:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"   ✓ Translated {translated_count} {model_name} instance(s)"
                        )
                    )
                    total_translated += translated_count
        
        # Summary
        self.stdout.write("\n" + "="*50)
        if options['dry_run']:
            self.stdout.write(
                self.style.WARNING("DRY RUN - No actual translations were made")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"✓ Successfully translated {total_translated} instances"
                )
            )
