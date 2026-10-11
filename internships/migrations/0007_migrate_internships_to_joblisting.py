from django.conf import settings
from django.db import migrations


def migrate_internships_to_joblistings(apps, schema_editor):
    """
    Fusion: toutes les données du modèle Internship sont copiées dans le
    modèle unifié website.JobListing (category='internship').
    Les FK de JobApplication et Intern sont repointées dans les migrations
    suivantes (après retarget des contraintes vers website_joblisting).
    Aucune donnée n'est perdue.
    """
    Internship = apps.get_model('internships', 'Internship')
    InternshipCategory = apps.get_model('internships', 'InternshipCategory')
    JobListing = apps.get_model('website', 'JobListing')
    JobApplication = apps.get_model('website', 'JobApplication')

    contact_email = getattr(settings, 'DEFAULT_FROM_EMAIL', '') or 'info@codegrowthalive.com'

    for internship in Internship.objects.all().order_by('pk'):
        category_name = ''
        if internship.category_id:
            cat = InternshipCategory.objects.filter(pk=internship.category_id).first()
            if cat:
                category_name = cat.name

        tags = internship.tags or ''
        if category_name:
            tag_items = [t.strip() for t in tags.split(',') if t.strip()]
            if category_name.lower() not in [t.lower() for t in tag_items]:
                tag_items.append(category_name)
            tags = ', '.join(tag_items)

        description = internship.description or ''
        short_description = ' '.join(description.split())[:497]
        if len(' '.join(description.split())) > 500:
            short_description += '...'

        slug = internship.slug or f'stage-{internship.pk}'
        base_slug = slug
        counter = 1
        while JobListing.objects.filter(slug=slug).exists():
            slug = f'{base_slug}-{counter}'
            counter += 1

        JobListing.objects.create(
            title=internship.title,
            slug=slug,
            description=description,
            short_description=short_description,
            category='internship',
            department_id=internship.department_id,
            cover_image=internship.cover_image,
            duration=internship.duration or '',
            work_mode=internship.work_mode or 'hybrid',
            available_positions=internship.available_positions or 1,
            experience_level='student',
            responsibilities=internship.responsibilities or '',
            requirements=internship.requirements or '',
            tags=tags,
            required_skills=internship.required_skills or '',
            service_pole=category_name,
            salary_min=None,
            salary_max=None,
            salary_currency='USD',
            benefits=internship.benefits or '',
            questions={},
            location=internship.location or 'Bukavu, RDC',
            is_remote=(internship.work_mode == 'remote'),
            status=internship.status or 'draft',
            contact_email=contact_email,
            contact_person='',
            application_count=JobApplication.objects.filter(internship_id=internship.pk).count(),
            created_at=internship.created_at,
            updated_at=internship.updated_at,
            published_at=internship.published_at,
            deadline=internship.deadline,
        )


def unmigrate_internships_from_joblistings(apps, schema_editor):
    # Restauration non supportée: les anciennes lignes Internship seraient perdues.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('internships', '0006_remark'),
        ('website', '0030_joblisting_unified_category'),
    ]

    operations = [
        migrations.RunPython(migrate_internships_to_joblistings, unmigrate_internships_from_joblistings),
    ]
