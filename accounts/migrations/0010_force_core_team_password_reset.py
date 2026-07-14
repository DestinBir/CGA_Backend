"""
Data migration: force all existing core team users to change their password.
Must run after 0009 (which adds the must_change_password field).
"""

from django.db import migrations


def force_password_reset(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    updated = User.objects.filter(is_core_team=True).update(must_change_password=True)
    print(f"✓ Marked {updated} core team user(s) for password reset.")


def reverse_force_password_reset(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    User.objects.filter(is_core_team=True).update(must_change_password=False)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0009_user_must_change_password"),
    ]

    operations = [
        migrations.RunPython(force_password_reset, reverse_force_password_reset),
    ]
