from django.db import migrations
from django.utils.text import slugify


CATEGORIES = [
    'Software Engineering',
    'Artificial Intelligence',
    'Machine Learning',
    'Computer Vision',
    'Backend Development',
    'Frontend Development',
    'Mobile Development',
    'Cloud Computing',
    'Cybersecurity',
    'DevOps',
    'UI/UX',
    'Data Science',
    'Research',
    'Marketing',
    'Business',
    'Finance',
    'HR',
    'Legal',
    'Custom',
]

DEPARTMENTS = [
    'CODEGA',
    'CGA DESIGN',
    'CGA NETWORK',
    'Education & Formation',
    'Administration',
]


def seed_defaults(apps, schema_editor):
    InternshipCategory = apps.get_model('internships', 'InternshipCategory')
    Department = apps.get_model('internships', 'Department')
    for name in CATEGORIES:
        InternshipCategory.objects.get_or_create(name=name, defaults={'slug': slugify(name)})
    for name in DEPARTMENTS:
        Department.objects.get_or_create(name=name, defaults={'slug': slugify(name)})


def unseed_defaults(apps, schema_editor):
    InternshipCategory = apps.get_model('internships', 'InternshipCategory')
    Department = apps.get_model('internships', 'Department')
    InternshipCategory.objects.filter(name__in=CATEGORIES).delete()
    Department.objects.filter(name__in=DEPARTMENTS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('internships', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_defaults, unseed_defaults),
    ]
