from dataclasses import dataclass, field 
from datetime import datetime 
from typing import Optional 

@dataclass
class ReindexEvent:
    """
    Fired daily for every list regardless of activity.
    V=0 T=0 is your inactivity signal.
    
    Example log lines:
        30 Jun 2026 00:00:00 Reindexing BUS-FACULTY-MARKETING-L LOG2606...
        Load_index: V=0 T=0 size=576k
    """
    list_name:    str
    timestamp:    datetime
    log_period:   str # raw "2606" → parse to "2026-06"
    year_month:   str # computed "2026-06"
    volume:       int # V= value — number of messages
    threads:      int # T= value — number of threads
    size_kb:      int # size in kilobytes

@dataclass
class MailDistEvent:
    """
    Only fired when a real email is actually sent.
    Gives you last_post_date and posts_per_month.
    
    Example log lines:
        30 Jun 2026 00:00:00 Distributing mail ("CSCC-L") from owner-CSCC-L@LISTS.QUEENSU.CA...
        30 Jun 2026 00:00:00 Mail posted via SMTP to isolde.seidenlong@ALUMNI.UTORONTO.CA.
        30 Jun 2026 00:00:00 Enqueued for background delivery, ID=205DF011
        30 Jun 2026 00:00:00 Done - 1 outbound file (1 rcpt).
    """
    list_name:    str
    timestamp:    datetime
    sender:       str
    delivery_id:  Optional[str]   # links to BG delivery events
    rcpt_count:   Optional[int]   # from Done line

@dataclass
class DigestDistEvent:
    """
    Also counts as activity — digest mode posts.
    
    Example log line:
        30 Jun 2026 00:00:00 CSCC-L digest (regular) is being distributed...
    """
    list_name:    str
    timestamp:    datetime
    digest_type:  str        # regular | MIME | HTML
    delivery_id:  Optional[str]
    rcpt_count:   Optional[int]

@dataclass
class BounceEvent:
    """
    Nondelivery report — feeds your bounce rate metric.
    
    Example log lines:
        30 Jun 2026 00:00:07 From MAILER@...: X-ADMMAIL owner-marhst-l MAILER-DAEMON
        30 Jun 2026 00:00:07 Automatic nondelivery report processing for MARHST-L:
        30 Jun 2026 00:00:07 -> 1 monitoring entry updated
    """
    list_name:     str
    timestamp:     datetime
    bounce_count:  int

@dataclass
class DeliveryEvent:
    """
    Links mail sends to their final delivery outcome.
    
    Example log lines:
        Starting background delivery for 205DF011 (0/1)
        Finished background delivery for 205DF011 (1)
    """
    delivery_id:      str
    timestamp:        datetime
    total_recipients: int
    delivered_count:  int
    success:          bool    # delivered_count == total_recipients



