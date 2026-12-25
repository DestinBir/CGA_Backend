from django.db import migrations, models
import django.db.models.deletion


def update_intern_fks(apps, schema_editor):
    Intern = apps.get_model('internships', 'Intern')
    JobApplication = apps.get_model('website', 'JobApplication')
    Application = apps.get_model('internships', 'Application')

    for intern in Intern.objects.select_related('application').all():
        if intern.application_id:
            old_app = Application.objects.filter(pk=intern.application_id).first()
            if old_app:
                job_app = JobApplication.objects.filter(
                    application_type='internship',
                    email=old_app.email,
                ).order_by('-created_at').first()
                if job_app:
                    intern.application = job_app
                    intern.save(update_fields=['application'])


def reverse_update_intern_fks(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("internships", "0004_migrate_intern_fk_to_jobapplication"),
        ("website", "0028_migrate_applications_to_jobapplication"),
    ]

    operations = [
        migrations.RunPython(update_intern_fks, reverse_update_intern_fks),
        migrations.DeleteModel(
            name='Application',
        ),
    ]
