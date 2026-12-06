from datetime import timezone

from app.core.utils.time import to_utc_naive
from app.db.models import AdditionalUsageHistory


def additional_window_expires_at(entry: AdditionalUsageHistory) -> float:
    minutes = entry.window_minutes if entry.window_minutes is not None and entry.window_minutes > 0 else 7 * 24 * 60
    recorded_at = to_utc_naive(entry.recorded_at).replace(tzinfo=timezone.utc)
    return recorded_at.timestamp() + minutes * 60


def additional_window_is_current(entry: AdditionalUsageHistory, now: float) -> bool:
    return now <= additional_window_expires_at(entry)


def reserve_window_is_standby(entry: AdditionalUsageHistory) -> bool:
    return entry.used_percent == 0 and (
        entry.reset_at is None or abs(entry.reset_at - additional_window_expires_at(entry)) <= 5 * 60
    )
