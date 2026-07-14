from datetime import datetime
from models.events import DeliveryEvent
from extractors.patterns import RE_TIMESTAMP, RE_BG_START, RE_BG_FINISH, should_skip
from extractors.reindex_extractor import try_extract_reindex, try_complete_reindex
from extractors.mail_extractor import (
    try_extract_mail,
    try_extract_digest,
    try_attach_enqueue,
    try_attach_done
)
from extractors.bounce_extractor import (
    try_extract_admmail,
    try_extract_nondelivery,
    try_complete_bounce,
    is_temporary_bounce,
)

TIMESTAMP_FORMAT = '%d %b %Y %H:%M:%S'


def parse_log_file(filepath: str) -> dict:
    """
    Reads a single log file and returns all extracted events.
    This file is now ONLY responsible for:
        1. Reading lines
        2. Buffering multi-line events
        3. Calling the right extractor for each event type
        4. Collecting results

    All extraction logic lives in the extractor files.
    """
    results = {
        'reindex_events':  [],
        'mail_events':     [],
        'digest_events':   [],
        'bounce_events':   [],
        'delivery_events': []
    }

    # ── Line buffering state ─────────────────────────────────────────────────
    current_ts  = None
    current_msg = []

    # ── Pending cross-block states ───────────────────────────────────────────
    # These exist because some events span multiple timestamp blocks
    pending_reindex = None   # waiting for Load_index line
    pending_mail    = None   # waiting for Enqueue + Done lines
    pending_digest  = None   # waiting for Enqueue + Done lines
    pending_bounce  = None   # waiting for monitoring entry count line

    # Delivery events matched by ID across blocks
    delivery_starts = {}     # { delivery_id: (timestamp, total_recipients) }


    def flush_event(ts: datetime, lines: list):
        """
        Called every time a new timestamp is found.
        Processes the previously buffered lines by calling extractors.
        Order matters — pending completions are checked before new extractions.
        """
        nonlocal pending_reindex, pending_mail, pending_digest, pending_bounce

        if not lines:
            return

        first_line   = lines[0]
        continuation = lines[1:]

        # ── Step 1: Skip known system noise immediately ──────────────────────
        # Do not clear pending mail/digest/bounce — skip lines often sit
        # between Distributing mail and Enqueue/Done (e.g. Mail posted via SMTP).
        if should_skip(first_line):
            return

        # ── Step 2: Try to COMPLETE any pending cross-block states ───────────
        # Always check pending completions before trying new extractions
        # because the first line of this block might be a continuation

        # Reindex — waiting for Load_index line
        completed = try_complete_reindex(first_line, pending_reindex)
        if completed:
            results['reindex_events'].append(completed)
            pending_reindex = None
            return

        # Bounce — waiting for "-> N monitoring entry" line
        completed = try_complete_bounce(first_line, pending_bounce)
        if completed:
            results['bounce_events'].append(completed)
            pending_bounce = None
            return

        # Temporary bounce errors — discard pending without recording
        if pending_bounce and is_temporary_bounce(first_line):
            pending_bounce = None
            return

        # ── Step 3: Clear stale pending states ───────────────────────────────
        # Keep pending_bounce alive across the Automatic nondelivery line
        # (it will re-bind list name below). Clear only on unrelated events.
        if pending_reindex:
            pending_reindex = None
        if pending_bounce and not first_line.startswith(
            'Automatic nondelivery report processing for'
        ):
            pending_bounce = None

        # ── Step 4: Try new event extractions ────────────────────────────────

        # ── REINDEX ─────────────────────────────────────────────────────────
        event, pending = try_extract_reindex(first_line, continuation, ts)
        if event:
            results['reindex_events'].append(event)
            return
        if pending:
            pending_reindex = pending
            return

        # ── MAIL DISTRIBUTION ────────────────────────────────────────────────
        event, is_complete = try_extract_mail(first_line, continuation, ts)
        if event:
            if is_complete:
                results['mail_events'].append(event)
            else:
                # Still waiting for Done line in a later block
                pending_mail = event
            return

        # ── DIGEST DISTRIBUTION ──────────────────────────────────────────────
        event, is_complete = try_extract_digest(first_line, continuation, ts)
        if event:
            if is_complete:
                results['digest_events'].append(event)
            else:
                pending_digest = event
            return

        # ── ENQUEUE (sometimes arrives as its own timestamped line) ──────────
        # Attaches delivery ID to whichever pending event is waiting
        if try_attach_enqueue(first_line, pending_mail, pending_digest):
            return

        # ── DONE LINE (sometimes arrives as its own timestamped line) ────────
        completed_mail, completed_digest = try_attach_done(
            first_line, pending_mail, pending_digest
        )
        if completed_mail:
            results['mail_events'].append(completed_mail)
            pending_mail = None
            return
        if completed_digest:
            results['digest_events'].append(completed_digest)
            pending_digest = None
            return

        # ── BACKGROUND DELIVERY START ────────────────────────────────────────
        # Store by delivery_id — matched to Finish line below
        m = RE_BG_START.match(first_line)
        if m:
            delivery_id = m.group(1)
            total       = int(m.group(3))
            delivery_starts[delivery_id] = (ts, total)
            return

        # ── BACKGROUND DELIVERY FINISH ───────────────────────────────────────
        m = RE_BG_FINISH.match(first_line)
        if m:
            delivery_id     = m.group(1)
            delivered_count = int(m.group(2))
            if delivery_id in delivery_starts:
                start_ts, total = delivery_starts.pop(delivery_id)
                results['delivery_events'].append(DeliveryEvent(
                    delivery_id      = delivery_id,
                    timestamp        = ts,
                    total_recipients = total,
                    delivered_count  = delivered_count,
                    success          = delivered_count == total
                ))
            return

        # ── ADMMAIL BOUNCE TRIGGER ───────────────────────────────────────────
        pending = try_extract_admmail(first_line, ts)
        if pending:
            pending_bounce = pending
            return

        # ── NONDELIVERY REPORT ───────────────────────────────────────────────
        event, pending = try_extract_nondelivery(first_line, continuation, ts)
        if event:
            results['bounce_events'].append(event)
            return
        if pending:
            pending_bounce = pending
            return

        # If nothing matched — line is unrecognised, silently ignore


    # ── MAIN READ LOOP ───────────────────────────────────────────────────────
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for raw_line in f:
            line     = raw_line.rstrip('\n')
            ts_match = RE_TIMESTAMP.match(line)

            if ts_match:
                # New timestamp found — flush the previously buffered event
                if current_ts is not None:
                    flush_event(current_ts, current_msg)

                # Start buffering new event
                current_ts  = datetime.strptime(
                    ts_match.group(1), TIMESTAMP_FORMAT
                )
                current_msg = [ts_match.group(2)]
            else:
                # Continuation line — strip LISTSERV "> " reply prefix only
                cleaned = line[2:].strip() if line.startswith('> ') else line.strip()
                if cleaned:
                    current_msg.append(cleaned)

        # Flush the very last event at end of file
        if current_ts is not None:
            flush_event(current_ts, current_msg)

    return results