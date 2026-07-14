import pandas as pd


ALUMNI_MARKERS = ('alumni', '@alumni.')
QUEENSU_DOMAIN = 'queensu.ca'


def load_csv(file_path: str) -> pd.DataFrame:
    """Load CSV, drop duplicate columns, normalize column names."""
    df = pd.read_csv(file_path)

    df = df.loc[:, ~df.columns.duplicated()]

    df.columns = (
        df.columns
          .str.strip()
          .str.replace(' ', '_', regex=False)
          .str.replace('-', '_', regex=False)
    )
    # Drop empty trailing columns from trailing commas in the CSV
    df = df.loc[:, [c for c in df.columns if c and not c.startswith('Unnamed')]]
    return df


def select_useful_columns(df: pd.DataFrame) -> pd.DataFrame:
    useful_columns = [
        'List_Names',
        'Subscribers',
        'Send',
        'Subscription',
        'Confidential',
        'Owner',
        'Editor',
        'Moderator',
        'Notebook',
        'Change_Log',
        'Notify',
        'Auto_Delete',
        'Errors_To',
        'Sub_Lists',
        'Review',
    ]
    existing = [c for c in useful_columns if c in df.columns]
    return df[existing].copy()


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    df = df.replace(r'^\s*$', pd.NA, regex=True)

    if 'Subscribers' in df.columns:
        df['Subscribers'] = (
            pd.to_numeric(df['Subscribers'], errors='coerce')
              .fillna(0)
              .astype(int)
        )

    if 'List_Names' in df.columns:
        df['List_Names'] = df['List_Names'].astype(str).str.strip()

    return df


def add_owner_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Derive risk flags used by the inactivity metrics."""
    owner = df.get('Owner', pd.Series('', index=df.index)).fillna('').astype(str)
    owner_lower = owner.str.lower()

    df['is_alumni_owner'] = owner_lower.apply(
        lambda s: any(m in s for m in ALUMNI_MARKERS)
    )

    # External = has at least one owner email that is not @queensu.ca
    def _has_external(s: str) -> bool:
        emails = [t for t in s.replace(',', ' ').split() if '@' in t]
        if not emails:
            return False
        return any(QUEENSU_DOMAIN not in e.lower() for e in emails)

    df['is_external_owner'] = owner_lower.apply(_has_external)
    df['has_zero_subs'] = df.get('Subscribers', 0) == 0

    notify = df.get('Notify', pd.Series('', index=df.index)).fillna('').astype(str)
    auto_del = df.get('Auto_Delete', pd.Series('', index=df.index)).fillna('').astype(str)

    df['notify_off'] = notify.str.strip().str.lower().str.startswith('no')
    df['auto_delete_off'] = auto_del.str.strip().str.lower().str.startswith('no')

    return df


def parse_csv(file_path: str) -> pd.DataFrame:
    """Full CSV pipeline used by main.py."""
    df = load_csv(file_path)
    df = clean_data(df)
    df = select_useful_columns(df)
    df = add_owner_flags(df)
    return df
