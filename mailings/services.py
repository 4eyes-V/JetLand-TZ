import logging
import random
import time
from zipfile import BadZipFile
from pathlib import Path

from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .models import OutgoingEmail


logger = logging.getLogger(__name__)


EXPECTED_HEADERS = ['external_id', 'user_id', 'email', 'subject', 'message']


class ImportErrorBase(Exception):
    """Base exception for import errors."""


class InvalidFileError(ImportErrorBase):
    """Raised when file is invalid or headers are incorrect."""


def import_mailings_from_xlsx(file_path: str) -> dict:
    path = Path(file_path)

    if not path.exists():
        raise InvalidFileError('File does not exist.')

    if path.suffix.lower() != '.xlsx':
        raise InvalidFileError('Only .xlsx files are supported.')

    try:
        workbook = load_workbook(filename=path, read_only=True)
    except (BadZipFile, InvalidFileException, KeyError) as exc:
        raise InvalidFileError('File is not a valid XLSX workbook.') from exc

    worksheet = workbook.active

    rows = worksheet.iter_rows(values_only=True)

    try:
        headers = next(rows)
    except StopIteration as exc:
        raise InvalidFileError('File is empty.') from exc

    normalized_headers = [str(header).strip() if header is not None else '' for header in headers]
    if normalized_headers != EXPECTED_HEADERS:
        raise InvalidFileError(
            f'Invalid headers. Expected: {EXPECTED_HEADERS}, got: {normalized_headers}'
        )

    stats = {
        'processed_rows': 0,
        'created_records': 0,
        'skipped_records': 0,
        'error_rows': 0,
    }

    for row in rows:
        stats['processed_rows'] += 1

        try:
            row_data = _parse_row(row)
            created = _import_row(row_data)

            if created:
                stats['created_records'] += 1
            else:
                stats['skipped_records'] += 1

        except Exception as exc:
            stats['error_rows'] += 1
            logger.exception('Failed to process row %s: %s', row, exc)

    return stats


def _parse_row(row: tuple) -> dict:
    if len(row) < 5:
        raise ValueError('Row does not contain enough columns.')

    external_id, user_id, email, subject, message = row[:5]

    if not external_id:
        raise ValueError('external_id is required.')
    if not user_id:
        raise ValueError('user_id is required.')
    if not email:
        raise ValueError('email is required.')

    try:
        validate_email(str(email).strip())
    except ValidationError as exc:
        raise ValueError('email is invalid.') from exc
    if not subject:
        raise ValueError('subject is required.')
    if not message:
        raise ValueError('message is required.')

    return {
        'external_id': str(external_id).strip(),
        'user_id': int(user_id),
        'email': str(email).strip(),
        'subject': str(subject).strip(),
        'message': str(message).strip(),
    }


@transaction.atomic
def _import_row(row_data: dict) -> bool:
    outgoing_email, created = OutgoingEmail.objects.get_or_create(
        external_id=row_data['external_id'],
        defaults={
            'user_id': row_data['user_id'],
            'email': row_data['email'],
            'subject': row_data['subject'],
            'message': row_data['message'],
            'status': OutgoingEmail.Status.PENDING,
        },
    )

    if not created:
        return False

    _send_email(outgoing_email)
    return True


def _send_email(outgoing_email: OutgoingEmail) -> None:
    delay = random.randint(5, 20)
    time.sleep(delay)

    logger.info(
        'Sent email to %s | subject=%s | external_id=%s',
        outgoing_email.email,
        outgoing_email.subject,
        outgoing_email.external_id,
    )

    outgoing_email.status = OutgoingEmail.Status.SENT
    outgoing_email.sent_at = timezone.now()
    outgoing_email.save(update_fields=['status', 'sent_at'])