from django.db import migrations

APPLICATION_STATUS_MAP = {
    'submitted': 'new',
    'screening': 'screening',
    'interview': 'interview',
    'accepted': 'accepted',
    'rejected': 'rejected',
    'withdrawn': 'archived',
}


def migrate_applications_to_jobapplication(apps, schema_editor):
    Application = apps.get_model('internships', 'Application')
    JobApplication = apps.get_model('website', 'JobApplication')
    ContentType = apps.get_model('contenttypes', 'ContentType')
    Permission = apps.get_model('auth', 'Permission')

    for app in Application.objects.all():
        JobApplication.objects.create(
            application_type='internship',
            internship_id=app.internship_id,
            applicant=app.applicant,
            photo=app.photo,
            full_name=f"{app.first_name} {app.last_name}".strip(),
            first_name=app.first_name,
            last_name=app.last_name,
            email=app.email,
            phone=app.phone,
            country=app.country,
            city=app.city,
            university=app.university,
            faculty=app.faculty,
            degree=app.degree,
            graduation_year=app.graduation_year,
            skills=app.skills,
            experience=app.experience,
            availability=app.availability,
            desired_position=app.internship.title if app.internship_id else '',
            cover_letter=app.motivation,
            cover_letter_file=app.cover_letter,
            cv=app.resume,
            transcript=app.transcript,
            additional_files=app.additional_files,
            consent=app.consent,
            status=APPLICATION_STATUS_MAP.get(app.status, 'new'),
            notes=app.internal_notes,
            created_at=app.created_at,
            updated_at=app.updated_at,
        )


def reverse_migration(apps, schema_editor):
    JobApplication = apps.get_model('website', 'JobApplication')
    JobApplication.objects.filter(application_type='internship').delete()


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0027_jobapplication_additional_files_and_more"),
    ]

    operations = [
        migrations.RunPython(migrate_applications_to_jobapplication, reverse_migration),
    ]
