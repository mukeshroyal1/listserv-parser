import os
import zipfile
import logging
from parsers.log_file_parser import parse_log_file

logger = logging.getLogger(__name__)


def process_zip(path: str) -> dict:
    """
    Handles two input types automatically:
        1. Zip file  → extracts and parses all .log files inside
        2. Folder    → parses all .log files in the folder

    Returns merged results across all files.
    """
    all_results = {
        'reindex_events':  [],
        'mail_events':     [],
        'digest_events':   [],
        'bounce_events':   [],
        'delivery_events': []
    }

    # ── Detect input type ────────────────────────────────────────────────────
    if path.endswith('.zip'):
        # Zip file — extract first then collect .log files
        extract_dir = path.replace('.zip', '_extracted')
        logger.info(f"Extracting zip: {path}")
        with zipfile.ZipFile(path, 'r') as z:
            z.extractall(extract_dir)
        log_files = _collect_log_files(extract_dir)

    elif os.path.isdir(path):
        # Already a folder
        logger.info(f"Folder mode: {path}")
        log_files = _collect_log_files(path)

    else:
        logger.error(f"Path not recognised or not a zip/folder: {path}")
        return all_results

    # ── Parse each file ──────────────────────────────────────────────────────
    logger.info(f"Found {len(log_files)} .log file(s) to parse")

    for i, filepath in enumerate(sorted(log_files), 1):
        logger.info(f"  [{i}/{len(log_files)}] {os.path.basename(filepath)}")
        try:
            file_results = parse_log_file(filepath)
            for key in all_results:
                all_results[key].extend(file_results[key])
        except Exception as e:
            logger.error(f"  Failed on {filepath}: {e}")
            continue

    # ── Summary ──────────────────────────────────────────────────────────────
    logger.info(f"Parsing complete:")
    logger.info(f"  Reindex events:  {len(all_results['reindex_events'])}")
    logger.info(f"  Mail events:     {len(all_results['mail_events'])}")
    logger.info(f"  Digest events:   {len(all_results['digest_events'])}")
    logger.info(f"  Bounce events:   {len(all_results['bounce_events'])}")
    logger.info(f"  Delivery events: {len(all_results['delivery_events'])}")

    return all_results


def _collect_log_files(folder: str) -> list[str]:
    """
    Walks a folder and collects only .log files.
    Skips hidden folders created by Mac zip extractions.
    """
    log_files = []
    for root, dirs, files in os.walk(folder):
        # Skip hidden folders like __MACOSX
        dirs[:] = [d for d in dirs if not d.startswith('__')]
        for file in files:
            if file.endswith('.log'):
                log_files.append(os.path.join(root, file))
    return log_files