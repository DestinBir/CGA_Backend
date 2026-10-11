from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('internships', '0006_remark'),
        ('website', '0029_alter_quote_attachments_alter_quote_quote_document_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='joblisting',
            name='category',
            field=models.CharField(choices=[('internship', 'Stage'), ('full_time', 'Temps plein'), ('part_time', 'Temps partiel')], default='full_time', max_length=20, verbose_name='Catégorie'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='department',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='job_listings', to='internships.department', verbose_name='Département'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='cover_image',
            field=models.ImageField(blank=True, null=True, upload_to='internships/covers/', verbose_name='Image'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='duration',
            field=models.CharField(blank=True, max_length=100, verbose_name='Durée'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='work_mode',
            field=models.CharField(choices=[('remote', 'À distance'), ('hybrid', 'Hybride'), ('onsite', 'Présentiel')], default='hybrid', max_length=20, verbose_name='Mode de travail'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='available_positions',
            field=models.PositiveIntegerField(default=1, verbose_name='Places disponibles'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='responsibilities',
            field=models.TextField(blank=True, verbose_name='Responsabilités'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='requirements',
            field=models.TextField(blank=True, verbose_name='Prérequis'),
        ),
        migrations.AddField(
            model_name='joblisting',
            name='tags',
            field=models.CharField(blank=True, max_length=300, verbose_name='Tags'),
        ),
        migrations.RemoveField(
            model_name='joblisting',
            name='job_type',
        ),
    ]
