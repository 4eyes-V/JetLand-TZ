from pathlib import Path
from tempfile import NamedTemporaryFile

from django.test import TestCase
from openpyxl import Workbook

from mailings.models import OutgoingEmail
from mailings.services import import_mailings_from_xlsx


class ImportMailingsServiceTestCase(TestCase):
    def _create_xlsx_file(self, rows: list[list]):
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(['external_id', 'user_id', 'email', 'subject', 'message'])

        for row in rows:
            worksheet.append(row)

        temp_file = NamedTemporaryFile(suffix='.xlsx', delete=False)
        workbook.save(temp_file.name)
        return temp_file.name

    def test_import_mailings_creates_records(self):
        file_path = self._create_xlsx_file(
            [
                ['msg-001', 1, 'test1@example.com', 'Hello 1', 'Message 1'],
                ['msg-002', 2, 'test2@example.com', 'Hello 2', 'Message 2'],
            ]
        )

        stats = import_mailings_from_xlsx(file_path)

        self.assertEqual(stats['processed_rows'], 2)
        self.assertEqual(stats['created_records'], 2)
        self.assertEqual(stats['skipped_records'], 0)
        self.assertEqual(stats['error_rows'], 0)
        self.assertEqual(OutgoingEmail.objects.count(), 2)

        Path(file_path).unlink(missing_ok=True)

    def test_import_mailings_skips_duplicates(self):
        file_path = self._create_xlsx_file(
            [
                ['msg-001', 1, 'test1@example.com', 'Hello 1', 'Message 1'],
                ['msg-001', 1, 'test1@example.com', 'Hello 1', 'Message 1'],
            ]
        )

        stats = import_mailings_from_xlsx(file_path)

        self.assertEqual(stats['processed_rows'], 2)
        self.assertEqual(stats['created_records'], 1)
        self.assertEqual(stats['skipped_records'], 1)
        self.assertEqual(stats['error_rows'], 0)
        self.assertEqual(OutgoingEmail.objects.count(), 1)

        Path(file_path).unlink(missing_ok=True)