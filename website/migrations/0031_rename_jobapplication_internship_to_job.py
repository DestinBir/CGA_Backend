from django.db import migrations, models
import django.db.models.deletion


def build_pk_map(apps):
    """old Internship pk -> new JobListing pk (copie 1:1 par slug)."""
    Internship = apps.get_model('internships', 'Internship')
    JobListing = apps.get_model('website', 'JobListing')
    pk_map = {}
    for internship in Internship.objects.all().order_by('pk'):
        job = JobListing.objects.filter(slug=internship.slug).first()
        if job is None and internship.slug:
            job = JobListing.objects.filter(slug__startswith=f'{internship.slug}-').order_by('pk').first()
        if job is None:
            job = JobListing.objects.filter(title=internship.title, category='internship').order_by('pk').first()
        if job is not None:
            pk_map[internship.pk] = job.pk
    return pk_map


def remap_applications(apps, schema_editor):
    JobApplication = apps.get_model('website', 'JobApplication')
    pk_map = build_pk_map(apps)
    for application in JobApplication.objects.filter(job_id__isnull=False):
        new_pk = pk_map.get(application.job_id)
        if new_pk and new_pk != application.job_id:
            JobApplication.objects.filter(pk=application.pk).update(job_id=new_pk)


def unremap_applications(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('internships', '0007_migrate_internships_to_joblisting'),
        ('website', '0030_joblisting_unified_category'),
    ]

    operations = [
        # L'ancien index porte sur le champ 'internship': il doit disparaître
        # avant le rename (sinon la reconstruction SQLite échoue).
        migrations.RemoveIndex(
            model_name='jobapplication',
            name='website_job_interns_e4a9ab_idx',
        ),
        migrations.RenameField(
            model_name='jobapplication',
            old_name='internship',
            new_name='job',
        ),
        migrations.AlterField(
            model_name='jobapplication',
            name='job',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='job_applications', to='website.joblisting', verbose_name='Annonce'),
        ),
        # La contrainte FK référence désormais website_joblisting: on peut
        # remapper les valeurs vers les nouveaux pks en toute sécurité.
        migrations.RunPython(remap_applications, unremap_applications),
        migrations.AddIndex(
            model_name='jobapplication',
            index=models.Index(fields=['job', 'status'], name='website_job_job_id_8dd1cf_idx'),
        ),
    ]
