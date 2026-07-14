"""Join CSV list inventory with parsed log events for metrics."""

from collections import defaultdict


def join_data(
    csv_df,
    reindex_events: list,
    mail_events: list,
    digest_events: list,
    bounce_events: list,
    delivery_events: list | None = None,
) -> dict:
    """
    Groups log events by list name so metrics_calculator only does math.

    Returns:
        monthly_volume   { list_name: { year_month: {volume, threads} } }
        post_timestamps  { list_name: [ {timestamp, type} ] }
        total_deliveries { list_name: int }   # sum of Done rcpt_count
        total_bounces    { list_name: int }   # sum of bounce_count
        ghost_lists      set of CSV list names never seen in any log event
    """
    monthly_volume: dict = defaultdict(dict)
    post_timestamps: dict = defaultdict(list)
    total_deliveries: dict = defaultdict(int)
    total_bounces: dict = defaultdict(int)

    seen_lists: set[str] = set()

    # ── Reindex → monthly volume (keep max V/T per month) ────────────────────
    for e in reindex_events:
        name = e.list_name
        seen_lists.add(name)
        existing = monthly_volume[name].get(e.year_month)
        if existing is None or e.volume >= existing['volume']:
            monthly_volume[name][e.year_month] = {
                'volume': e.volume,
                'threads': e.threads,
            }

    # ── Mail posts ───────────────────────────────────────────────────────────
    for e in mail_events:
        name = e.list_name
        seen_lists.add(name)
        post_timestamps[name].append({
            'timestamp': e.timestamp,
            'type': 'mail',
        })
        if e.rcpt_count:
            total_deliveries[name] += e.rcpt_count

    # ── Digest / index posts ─────────────────────────────────────────────────
    for e in digest_events:
        name = e.list_name
        seen_lists.add(name)
        post_timestamps[name].append({
            'timestamp': e.timestamp,
            'type': 'digest',
        })
        if e.rcpt_count:
            total_deliveries[name] += e.rcpt_count

    # ── Bounces ──────────────────────────────────────────────────────────────
    for e in bounce_events:
        name = e.list_name
        seen_lists.add(name)
        total_bounces[name] += e.bounce_count

    # ── Ghost lists: in CSV but never touched by logs ────────────────────────
    csv_names = set(csv_df['List_Names'].astype(str))
    # Case-insensitive matching (logs mix case, CSV is usually uppercase-ish)
    seen_upper = {n.upper() for n in seen_lists}
    ghost_lists = {n for n in csv_names if n.upper() not in seen_upper}

    # Remap delivery/bounce keys to CSV casing where possible
    name_lookup = {n.upper(): n for n in csv_names}

    def canon(n: str) -> str:
        return name_lookup.get(n.upper(), n)

    return {
        'monthly_volume':   {canon(k): v for k, v in monthly_volume.items()},
        'post_timestamps':  {canon(k): v for k, v in post_timestamps.items()},
        'total_deliveries': {canon(k): v for k, v in total_deliveries.items()},
        'total_bounces':    {canon(k): v for k, v in total_bounces.items()},
        'ghost_lists':      ghost_lists,
    }
