import re

# Timestamp pattern — day can be 1 or 2 digits (e.g. "1 Jan 2025" or "01 Jan 2025")
RE_TIMESTAMP = re.compile(
    r'^(\d{1,2}\s\w{3}\s\d{4}\s\d{2}:\d{2}:\d{2})\s(.+)$'
)

# Reindexing
# Line 1: Reindexing PHYSINSTRUCTORS-L LOG2412...
RE_REINDEX_START = re.compile(
    r'^Reindexing\s+(\S+)\s+LOG(\d{4})\.\.\.'
)

# Line 2: Load_index: V=2 T=3 size=2368k
RE_REINDEX_DATA = re.compile(
    r'^Load_index:\s+V=(\d+)\s+T=(\d+)\s+size=(\d+)k'
)

# Mail distribution
# Distributing mail ("MARHST-L") from owner-MARHST-L@LISTS.QUEENSU.CA...
RE_MAIL_DIST = re.compile(
    r'^Distributing mail\s+\("([^"]+)"\)\s+from\s+(\S+)\.\.\.'
)

# Digest / index distribution
# MARHST-L digest (regular) is being distributed...
# MARHST-L index (HTML) is being distributed...
RE_DIGEST_DIST = re.compile(
    r'^(\S+)\s+(?:digest|index)\s+\((\w+)\)\s+is being distributed\.\.\.'
)

# Enqueue ID — Enqueued for background delivery, ID=21EE1480
RE_ENQUEUE = re.compile(
    r'^Enqueued for background delivery,\s+ID=([A-F0-9]+)'
)

# Done — supports singular/plural: (1 rcpt) / (27 rcpts)
RE_DONE = re.compile(
    r'^Done\s+-\s+(\d+)\s+outbound file[s]?\s+\((\d+)\s+rcpts?\)\.'
)

# Background delivery
# Starting background delivery for 21EE1480 (0/27)
RE_BG_START = re.compile(
    r'^Starting background delivery for\s+([A-F0-9]+)\s+\((\d+)/(\d+)\)'
)

# Finished background delivery for 21EE1480 (27)
RE_BG_FINISH = re.compile(
    r'^Finished background delivery for\s+([A-F0-9]+)\s+\((\d+)\)'
)

# Bounce trigger
# From MAILER@...: X-ADMMAIL owner-marhst-l MAILER-DAEMON
# From MAILER@...: X-ADMMAIL owner-INROADS-L*cybersi**IDIRECT*-COM MAILER-DAEMON
RE_ADMMAIL = re.compile(
    r'^From\s+\S+:\s+X-ADMMAIL\s+owner-([^\s*]+)',
    re.IGNORECASE
)

# Automatic nondelivery report processing for MARHST-L:
RE_BOUNCE_LIST = re.compile(
    r'^Automatic nondelivery report processing for\s+(\S+?):'
)

# -> 1 monitoring entry updated  /  -> 2 monitoring entries updated
RE_BOUNCE_COUNT = re.compile(
    r'^->\s+(\d+)\s+monitoring entr(?:y|ies) updated'
)

# Temporary bounces — not counted as permanent bounce updates
RE_BOUNCE_TEMP = re.compile(
    r'^->\s+All errors temporary,\s+no action taken'
)

# Skip system noise
SKIP_PATTERNS = [
    re.compile(r'^Processing file \d+'),
    re.compile(r'^Processing mail from '),
    re.compile(r'^From LISTSERV@(?!LISTS\.QUEENSU\.CA)'),
    re.compile(r'^Distributing file "X-SUPD JOB"'),
    re.compile(r'^Distributing file "X-LUPD JOB"'),
    re.compile(r'^File "X-SUPD JOB"'),
    re.compile(r'^File "X-LUPD JOB"'),
    re.compile(r'^Cleaning up'),
    re.compile(r'^Building list indexes'),
    re.compile(r'^Rebuilding archive'),
    re.compile(r'^License activated'),
    re.compile(r'^Your maintenance'),
    re.compile(r'^LSVLUPD'),
    re.compile(r'^Rescheduled as:'),
    re.compile(r'^Expiring cookie from'),
    re.compile(r'^Sent information mail to'),
    re.compile(r'^Mail posted via SMTP'),
    re.compile(r'^Mail delivered to'),
    re.compile(r'^Generating daily nondelivery'),
]


def should_skip(message: str) -> bool:
    """Returns True if this line is system noise worth discarding."""
    return any(p.match(message) for p in SKIP_PATTERNS)
