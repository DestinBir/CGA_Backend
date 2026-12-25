from django.db import migrations, models


TECH_STACK_DEFAULTS = {
    'Python': {
        'icon_class': 'fab fa-python',
        'color': '#3776AB',
        'category': 'language',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/python/python-original.svg',
    },
    'Django': {
        'icon_class': 'fas fa-leaf',
        'color': '#092E20',
        'category': 'framework',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/django/django-plain.svg',
    },
    'React': {
        'icon_class': 'fab fa-react',
        'color': '#61DAFB',
        'category': 'framework',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/react/react-original.svg',
    },
    'Next.js': {
        'icon_class': 'fas fa-n',
        'color': '#000000',
        'category': 'framework',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/nextjs/nextjs-original.svg',
    },
    'PyTorch': {
        'icon_class': 'fas fa-fire',
        'color': '#EE4C2C',
        'category': 'framework',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/pytorch/pytorch-original.svg',
    },
    'JavaScript': {
        'icon_class': 'fab fa-js',
        'color': '#F7DF1E',
        'category': 'language',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/javascript/javascript-original.svg',
    },
    'TensorFlow': {
        'icon_class': 'fas fa-brain',
        'color': '#FF6F00',
        'category': 'framework',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/tensorflow/tensorflow-original.svg',
    },
    'Scikit-Learn': {
        'icon_class': 'fas fa-chart-line',
        'color': '#F7931E',
        'category': 'framework',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/scikitlearn/scikitlearn-original.svg',
    },
    'R': {
        'icon_class': 'fas fa-registered',
        'color': '#276DC3',
        'category': 'language',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/r/r-original.svg',
    },
    'Flutter': {
        'icon_class': 'fas fa-rocket',
        'color': '#02569B',
        'category': 'mobile',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/flutter/flutter-original.svg',
    },
    'Google': {
        'icon_class': 'fab fa-google',
        'color': '#4285F4',
        'category': 'cloud',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/google/google-original.svg',
    },
    'Solidity': {
        'icon_class': 'fas fa-cube',
        'color': '#363636',
        'category': 'language',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/solidity/solidity-original.svg',
    },
    'Dart': {
        'icon_class': 'fas fa-bullseye',
        'color': '#0175C2',
        'category': 'language',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/dart/dart-original.svg',
    },
    'Ethereum': {
        'icon_class': 'fab fa-ethereum',
        'color': '#3C3C3D',
        'category': 'tool',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/ethereum/ethereum-original.svg',
    },
    'C': {
        'icon_class': 'fas fa-c',
        'color': '#A8B9CC',
        'category': 'language',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/c/c-original.svg',
    },
    'C++': {
        'icon_class': 'fas fa-copyright',
        'color': '#00599C',
        'category': 'language',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/cplusplus/cplusplus-original.svg',
    },
    'SQL': {
        'icon_class': 'fas fa-database',
        'color': '#CC2927',
        'category': 'database',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/azuresqldatabase/azuresqldatabase-original.svg',
    },
    'PostgreSQL': {
        'icon_class': 'fas fa-database',
        'color': '#336791',
        'category': 'database',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/postgresql/postgresql-original.svg',
    },
    'Tailwind': {
        'icon_class': 'fas fa-wind',
        'color': '#06B6D4',
        'category': 'tool',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/tailwindcss/tailwindcss-original.svg',
    },
    'OpenCV': {
        'icon_class': 'fas fa-eye',
        'color': '#5C3EE8',
        'category': 'tool',
        'logo_url': 'https://cdn.jsdelivr.net/gh/devicons/devicon/icons/opencv/opencv-original.svg',
    },
}


def populate_technology_logo_urls(apps, schema_editor):
    Technology = apps.get_model('website', 'Technology')
    for index, (name, data) in enumerate(TECH_STACK_DEFAULTS.items(), start=1):
        Technology.objects.update_or_create(
            name=name,
            defaults={
                'icon_class': data['icon_class'],
                'color': data['color'],
                'category': data['category'],
                'logo_url': data['logo_url'],
                'order': index,
                'is_active': True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0015_alter_legalpage_options_alter_legalpage_content_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='technology',
            name='logo_url',
            field=models.URLField(blank=True, verbose_name='URL du logo'),
        ),
        migrations.RunPython(populate_technology_logo_urls, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='technology',
            name='logo',
        ),
    ]
