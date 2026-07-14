import pandas as pd
from datetime import date

TODAY = date.today()


def calculate_metrics(csv_df: pd.DataFrame, joined: dict) -> pd.DataFrame:
    """
    Computes all metrics per list using the pre-joined data from joiner.py.

    This file is now ONLY responsible for the math.
    All grouping and joining logic lives in joiner.py.

    What changed from the previous version:
        BEFORE → accepted raw event lists, did grouping itself
        NOW    → accepts already-grouped joined dict from joiner.py
    """

    # Unpack the joined data — all already grouped by list name
    monthly_volume   = joined['monthly_volume']    # { list_name: { year_month: {V,T} } }
    post_timestamps  = joined['post_timestamps']   # { list_name: [ {timestamp, type} ] }
    total_deliveries = joined['total_deliveries']  # { list_name: int }
    total_bounces    = joined['total_bounces']      # { list_name: int }
    ghost_lists      = joined['ghost_lists']        # set of list names never seen in logs

    metrics = []

    for _, row in csv_df.iterrows():
        list_name = row['List_Names']

        # ── Metric 1: Days since last post ───────────────────────────────────
        # Uses both mail and digest events — both count as activity
        posts = post_timestamps.get(list_name, [])
        if posts:
            last_post_date       = max(e['timestamp'] for e in posts).date()
            days_since_last_post = (TODAY - last_post_date).days
        else:
            last_post_date       = None
            days_since_last_post = None    # never posted in the log window

        # ── Metric 2: Posts per month ─────────────────────────────────────────
        # Uses Reindex V values — one entry per list per month
        months_data     = monthly_volume.get(list_name, {})
        total_months    = len(months_data)
        total_vol       = sum(v['volume'] for v in months_data.values())
        posts_per_month = round(total_vol / total_months, 2) if total_months > 0 else 0.0

        # ── Metric 3: Zero activity months ───────────────────────────────────
        # Count of months where Reindex showed V=0
        zero_months = sum(
            1 for v in months_data.values() if v['volume'] == 0
        )

        # ── Metric 4: Bounce rate ─────────────────────────────────────────────
        deliveries  = total_deliveries.get(list_name, 0)
        bounces     = total_bounces.get(list_name, 0)
        bounce_rate = round(bounces / deliveries, 4) if deliveries > 0 else 0.0

        # ── Metric 5: Never seen in logs ──────────────────────────────────────
        # List exists in CSV but has zero presence in any log file
        # Separate from zero activity — this means not even Reindex fired
        never_in_logs = list_name in ghost_lists

        # ── Metric 6: Inactivity score 0–100 ─────────────────────────────────
        score = compute_inactivity_score(
            days_since_last_post = days_since_last_post,
            posts_per_month_avg  = posts_per_month,
            zero_activity_months = zero_months,
            total_months         = total_months,
            subscriber_count     = row.get('Subscribers', 0),
            bounce_rate          = bounce_rate
        )

        metrics.append({
            # From CSV
            'list_name':             list_name,
            'subscribers':           row.get('Subscribers', 0),
            'owner':                 row.get('Owner', ''),
            'is_alumni_owner':       row.get('is_alumni_owner', False),
            'is_external_owner':     row.get('is_external_owner', False),
            'has_zero_subs':         row.get('has_zero_subs', False),
            'auto_delete_off':       row.get('auto_delete_off', False),
            'notify_off':            row.get('notify_off', False),
            # Computed from logs
            'last_post_date':        last_post_date,
            'days_since_last_post':  days_since_last_post,
            'posts_per_month':       posts_per_month,
            'zero_activity_months':  zero_months,
            'total_months_observed': total_months,
            'total_deliveries':      deliveries,
            'total_bounces':         bounces,
            'bounce_rate':           bounce_rate,
            'never_in_logs':         never_in_logs,
            'inactivity_score':      score
        })

    return pd.DataFrame(metrics)


def compute_inactivity_score(
    days_since_last_post: int | None,
    posts_per_month_avg:  float,
    zero_activity_months: int,
    total_months:         int,
    subscriber_count:     int,
    bounce_rate:          float
) -> float:
    """
    Produces a 0–100 inactivity score.
    Higher = more inactive = stronger decommission signal.

    Weights:
        40%  days since last post
        30%  low posting frequency
        20%  zero activity month ratio
        10%  zero subscribers
    """

    # Days score — None means never posted → maximum score
    if days_since_last_post is None:
        days_score = 100.0
    else:
        days_score = min(days_since_last_post / 730, 1.0) * 100

    # Frequency score — inverse of posts per month, capped at 1/month as active
    freq_score = max(0.0, 1.0 - (posts_per_month_avg / 1.0)) * 100

    # Zero month ratio score
    if total_months > 0:
        zero_ratio = zero_activity_months / total_months
    else:
        zero_ratio = 1.0
    zero_score = zero_ratio * 100

    # Subscriber score
    sub_score = 100.0 if subscriber_count == 0 else 0.0

    score = (
        0.40 * days_score +
        0.30 * freq_score +
        0.20 * zero_score +
        0.10 * sub_score
    )

    return round(min(score, 100.0), 1)