from django.core.management.base import BaseCommand, CommandError

from mailings.services import import_mailings_from_xlsx, InvalidFileError


class Command(BaseCommand):
    help = 'Import outgoing emails from XLSX file.'

    def add_arguments(self, parser):
        parser.add_argument(
            'file_path',
            type=str,
            help='Path to the XLSX file',
        )

    def handle(self, *args, **options):
        file_path = options['file_path']

        try:
            stats = import_mailings_from_xlsx(file_path)
        except InvalidFileError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS('Import completed successfully.'))
        self.stdout.write(f"Processed rows: {stats['processed_rows']}")
        self.stdout.write(f"Created records: {stats['created_records']}")
        self.stdout.write(f"Skipped records: {stats['skipped_records']}")
        self.stdout.write(f"Error rows: {stats['error_rows']}")