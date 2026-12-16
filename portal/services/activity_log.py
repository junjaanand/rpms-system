from pathlib import Path
from datetime import datetime
from django.conf import settings

from portal.models import ActivityLog, PortalUser


LOG_FILE_PATH = Path(settings.BASE_DIR) / 'activity_log.txt'


def log_activity(
    module_name: str,
    action_name: str,
    record_id: str | int | None = None,
    description: str = '',
    actor: PortalUser | None = None,
):
    ActivityLog.objects.create(
        user=actor,
        module_name=module_name[:60],
        action_name=action_name[:80],
        record_id=str(record_id)[:60] if record_id is not None else None,
        description=description[:500] if description else None,
        logged_at=datetime.now(),
    )

    line = f'{datetime.now().strftime("%Y-%m-%d %H:%M:%S")} | {module_name} | {action_name} | {record_id or "-"} | {description}\n'
    with open(LOG_FILE_PATH, 'a', encoding='utf-8') as f:
        f.write(line)
