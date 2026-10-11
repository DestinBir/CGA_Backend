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


def remap_interns(apps, schema_editor):
    Intern = apps.get_model('internships', 'Intern')
    pk_map = build_pk_map(apps)
    for intern in Intern.objects.all():
        new_pk = pk_map.get(intern.job_id)
        if new_pk and new_pk != intern.job_id:
            Intern.objects.filter(pk=intern.pk).update(job_id=new_pk)


def unremap_interns(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('internships', '0007_migrate_internships_to_joblisting'),
        ('website', '0031_rename_jobapplication_internship_to_job'),
    ]

    operations = [
        # L'ancien index porte sur le champ 'internship': il doit disparaître
        # avant le rename (sinon la reconstruction SQLite échoue).
        migrations.RemoveIndex(
            model_name='intern',
            name='internships_interns_a669d9_idx',
        ),
        migrations.RenameField(
            model_name='intern',
            old_name='internship',
            new_name='job',
        ),
        migrations.AlterField(
            model_name='intern',
            name='job',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='interns', to='website.joblisting', verbose_name='Annonce'),
        ),
        # La contrainte FK référence désormais website_joblisting: on peut
        # remapper les valeurs vers les nouveaux pks en toute sécurité.
        migrations.RunPython(remap_interns, unremap_interns),
        migrations.AddIndex(
            model_name='intern',
            index=models.Index(fields=['job', 'status'], name='internships_job_id_d86c07_idx'),
        ),
        migrations.DeleteModel(
            name='Internship',
        ),
        migrations.DeleteModel(
            name='InternshipCategory',
        ),
    ]
