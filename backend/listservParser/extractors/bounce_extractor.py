from datetime import datetime
from typing import Optional

from models.events import BounceEvent
from extractors.patterns import (
    RE_ADMMAIL,
    RE_BOUNCE_LIST,
    RE_BOUNCE_COUNT,
    RE_BOUNCE_TEMP,
)


def try_extract_admmail(first_line: str, ts: datetime) -> Optional[dict]:
    """
    Start of a bounce sequence from X-ADMMAIL.
    Returns a pending dict waiting for the monitoring count line.
    """
    m = RE_ADMMAIL.match(first_line)
    if not m:
        return None

    return {
        'list_name': m.group(1),
        'timestamp': ts,
    }


def try_extract_nondelivery(
    first_line: str,
    continuation: list,
    ts: datetime,
) -> tuple[Optional[BounceEvent], Optional[dict]]:
    """
    Automatic nondelivery report processing for LIST:
    May complete in-block if the count line is in continuation,
    otherwise returns pending waiting for the count line.
    Temporary errors are discarded (not counted as bounces).
    """
    m = RE_BOUNCE_LIST.match(first_line)
    if not m:
        return None, None

    list_name = m.group(1)
    pending = {
        'list_name': list_name,
        'timestamp': ts,
    }

    for line in continuation:
        if RE_BOUNCE_TEMP.match(line):
            return None, None  # temporary — not a countable bounce
        count = RE_BOUNCE_COUNT.match(line)
        if count:
            return BounceEvent(
                list_name=list_name,
                timestamp=ts,
                bounce_count=int(count.group(1)),
            ), None

    return None, pending


def try_complete_bounce(
    first_line: str,
    pending: Optional[dict],
) -> Optional[BounceEvent]:
    """Complete pending bounce when the monitoring update line arrives."""
    if not pending:
        return None

    if RE_BOUNCE_TEMP.match(first_line):
        # Signal completion with no event by returning a special sentinel
        # Caller expects BounceEvent | None — None means "not a count line".
        # Temporary lines should clear pending; return a BounceEvent with 0
        # is wrong. Caller checks truthiness of completed event.
        # We return None so caller won't append; caller must clear pending
        # when temporary is seen. Handled by checking RE_BOUNCE_TEMP in caller
        # via a dedicated path — see also clear-on-stale in log parser.
        return None

    count = RE_BOUNCE_COUNT.match(first_line)
    if not count:
        return None

    return BounceEvent(
        list_name=pending['list_name'],
        timestamp=pending['timestamp'],
        bounce_count=int(count.group(1)),
    )


def is_temporary_bounce(first_line: str) -> bool:
    """True when the line means the pending bounce should be discarded."""
    return bool(RE_BOUNCE_TEMP.match(first_line))
