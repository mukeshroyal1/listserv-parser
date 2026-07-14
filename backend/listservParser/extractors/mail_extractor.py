from datetime import datetime
from typing import Optional

from models.events import MailDistEvent, DigestDistEvent
from extractors.patterns import RE_MAIL_DIST, RE_DIGEST_DIST, RE_ENQUEUE, RE_DONE


def _attach_enqueue_done(event, continuation: list) -> bool:
    """
    Attach Enqueue / Done from continuation lines if present.
    Returns True if Done was found (event is complete).
    """
    complete = False
    for line in continuation:
        m = RE_ENQUEUE.match(line)
        if m:
            event.delivery_id = m.group(1)
            continue
        m = RE_DONE.match(line)
        if m:
            event.rcpt_count = int(m.group(2))
            complete = True
    return complete


def try_extract_mail(
    first_line: str,
    continuation: list,
    ts: datetime,
) -> tuple[Optional[MailDistEvent], bool]:
    """
    Returns (event, is_complete).
    is_complete is True when Done was in the same block.
    """
    m = RE_MAIL_DIST.match(first_line)
    if not m:
        return None, False

    event = MailDistEvent(
        list_name=m.group(1),
        timestamp=ts,
        sender=m.group(2),
        delivery_id=None,
        rcpt_count=None,
    )
    is_complete = _attach_enqueue_done(event, continuation)
    return event, is_complete


def try_extract_digest(
    first_line: str,
    continuation: list,
    ts: datetime,
) -> tuple[Optional[DigestDistEvent], bool]:
    """
    Digest/index announcements are activity signals on their own.
    Completes immediately — Enqueue/Done belong to the following
    Distributing mail block, not the digest line.
    """
    m = RE_DIGEST_DIST.match(first_line)
    if not m:
        return None, False

    event = DigestDistEvent(
        list_name=m.group(1),
        timestamp=ts,
        digest_type=m.group(2),
        delivery_id=None,
        rcpt_count=None,
    )
    # Optionally capture enqueue/done if they somehow share the block
    _attach_enqueue_done(event, continuation)
    return event, True


def try_attach_enqueue(
    first_line: str,
    pending_mail: Optional[MailDistEvent],
    pending_digest: Optional[DigestDistEvent],
) -> bool:
    """Attach delivery ID to the pending mail or digest event."""
    m = RE_ENQUEUE.match(first_line)
    if not m:
        return False

    delivery_id = m.group(1)
    if pending_mail is not None and pending_mail.delivery_id is None:
        pending_mail.delivery_id = delivery_id
        return True
    if pending_digest is not None and pending_digest.delivery_id is None:
        pending_digest.delivery_id = delivery_id
        return True
    return False


def try_attach_done(
    first_line: str,
    pending_mail: Optional[MailDistEvent],
    pending_digest: Optional[DigestDistEvent],
) -> tuple[Optional[MailDistEvent], Optional[DigestDistEvent]]:
    """
    Attach rcpt_count from Done line and return the completed event.
    Prefers pending_mail (real distributions) over digest.
    """
    m = RE_DONE.match(first_line)
    if not m:
        return None, None

    rcpt_count = int(m.group(2))

    if pending_mail is not None:
        pending_mail.rcpt_count = rcpt_count
        return pending_mail, None

    if pending_digest is not None:
        pending_digest.rcpt_count = rcpt_count
        return None, pending_digest

    # Spurious Done (e.g. X-SUPD JOB) with nothing pending — ignore
    return None, None
