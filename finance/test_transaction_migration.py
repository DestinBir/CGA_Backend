from datetime import date, datetime, timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class TransactionMigrationTests(TransactionTestCase):
    migrate_from = [('finance', '0017_expense_expense_amount_positive_and_more')]
    migrate_to = [('finance', '0018_rename_externaltransaction_transaction')]

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        OldTransaction = old_apps.get_model('finance', 'ExternalTransaction')
        Expense = old_apps.get_model('finance', 'Expense')
        user = get_user_model().objects.create_user(username='migration-user')
        created_at = datetime(2023, 5, 6, 12, 0, tzinfo=timezone.utc)
        updated_at = datetime(2023, 6, 7, 12, 0, tzinfo=timezone.utc)
        old = OldTransaction.objects.create(
            description='Historical supplier invoice',
            amount=Decimal('123.45'),
            paid_amount=Decimal('23.45'),
            transaction_type='expense',
            category='supplier_invoice',
            status='partial',
            counterparty_name='Supplier',
            reference='INV-42',
            ohada_account_code='401',
            ohada_account_label='Fournisseurs',
            transaction_date=date(2023, 5, 6),
            due_date=date(2023, 7, 1),
            paid_date=date(2023, 6, 7),
            recurrence='monthly',
            notes='Preserve notes',
            created_by_id=user.pk,
        )
        OldTransaction.objects.filter(pk=old.pk).update(created_at=created_at, updated_at=updated_at)
        Expense.objects.create(
            category='rent', description='Existing expense', amount=Decimal('50'),
            expense_date=date(2023, 5, 1), receipt='receipts/original.pdf',
        )
        self.transaction_id = old.pk
        self.user_id = user.pk
        self.created_at = created_at
        self.updated_at = updated_at

    def tearDown(self):
        MigrationExecutor(connection).migrate(self.migrate_to)
        super().tearDown()

    def test_existing_rows_survive_forward_and_reverse_migrations(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        apps = executor.loader.project_state(self.migrate_to).apps
        Transaction = apps.get_model('finance', 'Transaction')
        row = Transaction.objects.get(pk=self.transaction_id)
        self.assertEqual(row.amount, Decimal('123.45'))
        self.assertEqual(row.paid_amount, Decimal('23.45'))
        self.assertEqual(row.status, 'partial')
        self.assertEqual(row.counterparty_name, 'Supplier')
        self.assertEqual(row.reference, 'INV-42')
        self.assertEqual(row.ohada_account_code, '401')
        self.assertEqual(row.ohada_account_label, 'Fournisseurs')
        self.assertEqual(row.transaction_date, date(2023, 5, 6))
        self.assertEqual(row.due_date, date(2023, 7, 1))
        self.assertEqual(row.paid_date, date(2023, 6, 7))
        self.assertEqual(row.recurrence, 'monthly')
        self.assertEqual(row.notes, 'Preserve notes')
        self.assertEqual(row.created_by_id, self.user_id)
        self.assertEqual(row.created_at, self.created_at)
        self.assertEqual(row.updated_at, self.updated_at)
        self.assertEqual(apps.get_model('finance', 'Expense').objects.get().receipt.name, 'receipts/original.pdf')

        Transaction.objects.filter(pk=row.pk).update(notes='Updated after migration')
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        row = old_apps.get_model('finance', 'ExternalTransaction').objects.get(pk=self.transaction_id)
        self.assertEqual(row.notes, 'Updated after migration')
        self.assertEqual(row.created_by_id, self.user_id)
