from pathlib import Path
from django.conf import settings
from django.db import connection
from django.test.runner import DiscoverRunner


class RpmsTestRunner(DiscoverRunner):
    """Creates the legacy MySQL schema tables inside the isolated Django test DB."""

    def setup_databases(self, **kwargs):
        old_config = super().setup_databases(**kwargs)
        schema_path = Path(settings.BASE_DIR) / 'sql' / 'rpms_schema.sql'
        raw_sql = schema_path.read_text(encoding='utf-8')

        filtered_lines = []
        skip_prefixes = (
            'DROP DATABASE',
            'CREATE DATABASE',
            'CHARACTER SET',
            'COLLATE',
            'USE ',
        )
        for line in raw_sql.splitlines():
            stripped = line.strip().upper()
            if any(stripped.startswith(prefix) for prefix in skip_prefixes):
                continue
            filtered_lines.append(line)

        cleaned_sql = '\n'.join(filtered_lines)
        statements = [stmt.strip() for stmt in cleaned_sql.split(';') if stmt.strip()]

        with connection.cursor() as cursor:
            for stmt in statements:
                cursor.execute(stmt)

        return old_config
