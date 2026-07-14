from datetime import datetime
from typing import Optional

from models.events import ReindexEvent
from extractors.patterns import RE_REINDEX_START, RE_REINDEX_DATA


def _year_month_from_log_period(log_period: str) -> str:
    """Convert LOG YYMM (e.g. '2412') to '2024-12'."""
    yy = int(log_period[:2])
    mm = log_period[2:]
    year = 2000 + yy if yy < 70 else 1900 + yy
    return f'{year}-{mm}'


def _build_event(
    list_name: str,
    timestamp: datetime,
    log_period: str,
    volume: int,
    threads: int,
    size_kb: int,
) -> ReindexEvent:
    return ReindexEvent(
        list_name=list_name,
        timestamp=timestamp,
        log_period=log_period,
        year_month=_year_month_from_log_period(log_period),
        volume=volume,
        threads=threads,
        size_kb=size_kb,
    )


def try_extract_reindex(
    first_line: str,
    continuation: list,
    ts: datetime,
) -> tuple[Optional[ReindexEvent], Optional[dict]]:
    """
    Returns (event, pending).
      - Both set: shouldn't happen
      - event only: Load_index was in the same block
      - pending only: waiting for Load_index in a later block
    """
    m = RE_REINDEX_START.match(first_line)
    if not m:
        return None, None

    list_name = m.group(1)
    log_period = m.group(2)

    for line in continuation:
        data = RE_REINDEX_DATA.match(line)
        if data:
            return _build_event(
                list_name=list_name,
                timestamp=ts,
                log_period=log_period,
                volume=int(data.group(1)),
                threads=int(data.group(2)),
                size_kb=int(data.group(3)),
            ), None

    return None, {
        'list_name': list_name,
        'timestamp': ts,
        'log_period': log_period,
    }


def try_complete_reindex(
    first_line: str,
    pending: Optional[dict],
) -> Optional[ReindexEvent]:
    """Complete a pending reindex when Load_index arrives as its own block."""
    if not pending:
        return None

    data = RE_REINDEX_DATA.match(first_line)
    if not data:
        return None

    return _build_event(
        list_name=pending['list_name'],
        timestamp=pending['timestamp'],
        log_period=pending['log_period'],
        volume=int(data.group(1)),
        threads=int(data.group(2)),
        size_kb=int(data.group(3)),
    )
