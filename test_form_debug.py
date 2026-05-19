#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')
django.setup()

from website.models import JobListing
from website.forms import create_application_form_with_questions

job = JobListing.objects.get(slug='developpeur-django-senior')
print("Job questions:", job.questions)
print()

# Test form creation
form_data = {
    'full_name': 'Jean Dupont',
    'email': 'jean@example.com',
    'phone': '0123456789',
    'experience_level': 'mid',
    'portfolio_url': 'https://github.com/jean',
    'cover_letter': 'Je suis très intéressé par ce poste',
    'question_q1': 'Réponse à la première question',
    'question_q2': 'React',
    'question_q3': 'Intermédiaire',
    'question_q4': 'Docker',
}

form = create_application_form_with_questions(job, data=form_data)
print("Form is_valid:", form.is_valid())
if form.errors:
    print("Form errors:")
    for field, errors in form.errors.items():
        print(f"  {field}: {errors}")
print("Form fields:", list(form.fields.keys()))
print()

# Check field requirements
for field_name, field in form.fields.items():
    if 'question' in field_name or field_name in ['phone', 'service_pole', 'cv', 'portfolio_url', 'linkedin_url']:
        print(f"{field_name}: required={field.required}")
