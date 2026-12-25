from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('finance', '0017_expense_expense_amount_positive_and_more'),
    ]

    operations = [
        migrations.RenameModel(
            old_name='ExternalTransaction',
            new_name='Transaction',
        ),
        migrations.AlterModelOptions(
            name='transaction',
            options={
                'ordering': ['-transaction_date'],
                'verbose_name': 'Transaction',
                'verbose_name_plural': 'Transactions',
            },
        ),
    ]
