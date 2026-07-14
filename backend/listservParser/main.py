import os
import logging
from parsers.csv_parser import parse_csv
from parsers.batch_processor import process_zip
from pipeline.joiner import join_data
from pipeline.metrics_calculator import calculate_metrics

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s  %(levelname)s  %(message)s'
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, 'data', '260706_LISTSERV-List-Report.csv')
LOG_PATH = os.path.join(BASE_DIR, 'data')  # folder of .log files (or a .zip)
OUTPUT_DIR = os.path.join(BASE_DIR, 'output')


def main():
    csv_df = parse_csv(CSV_PATH)
    logging.info(f'Loaded {len(csv_df)} lists from CSV')

    log_data = process_zip(LOG_PATH)

    joined = join_data(
        csv_df=csv_df,
        reindex_events=log_data['reindex_events'],
        mail_events=log_data['mail_events'],
        digest_events=log_data['digest_events'],
        bounce_events=log_data['bounce_events'],
        delivery_events=log_data.get('delivery_events'),
    )

    metrics_df = calculate_metrics(csv_df=csv_df, joined=joined)

    preview_cols = [
        'list_name', 'subscribers', 'days_since_last_post',
        'posts_per_month', 'bounce_rate', 'inactivity_score'
    ]
    print(
        metrics_df[preview_cols]
        .sort_values('inactivity_score', ascending=False)
        .head(20)
        .to_string(index=False)
    )

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, 'list_metrics.csv')
    metrics_df.to_csv(out_path, index=False)
    print(f'Saved to {out_path}')


if __name__ == '__main__':
    main()
