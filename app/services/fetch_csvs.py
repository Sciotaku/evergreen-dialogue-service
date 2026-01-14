# Usage:
# from fetch_csvs import fetch_csvs
#
# # Get dialogues in memory (no disk writes)
# dialogues = fetch_csvs()
#
# # Each dialogue is a dict with metadata and CSV content:
# # {
# #   'dialogue_id': '...', 'name': '...', 'week': '...', 'team': '...',
# #   'topic': '...', 'author_name': '...', 'tab_name': '...', 
# #   'date_added': '...', 'meets_basic_requirements': '...', 
# #   'reviewed_status': '...', 'basic_reviewer': '...', 
# #   'advanced_reviewer': '...', 'date_of_most_recent_review': '...',
# #   'review_comments': '...', 'project_assistant_making_edits': '...',
# #   'due_date_for_edits': '...', 'changes_made': '...', 
# #   'second_review': '...', 'production_status': '...', 
# #   'dialogflow_team_member': '...', 'notes_from_production_team': '...',
# #   'notes': '...', 
# #   'dialogue_sheet': '...'  # CSV content as string
# # }
#
# # Access individual dialogue
# for dialogue in dialogues:
#     print(dialogue['name'])
#     df = pd.read_csv(StringIO(dialogue['dialogue_sheet']))


import os
import re
import time
import json
import requests
import numpy as np
import pandas as pd
from io import BytesIO, StringIO
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from google.oauth2.service_account import Credentials
from google.auth.transport.requests import Request
from pandas.io.excel._openpyxl import OpenpyxlReader
from dotenv import load_dotenv
from uuid import uuid4, uuid5, NAMESPACE_DNS

# Load environment variables
load_dotenv()

# --- Configuration & Constants ---
TRACKER_URL = 'https://docs.google.com/spreadsheets/d/1P1gkDzFJT0vhAe7u7NmzmBorJ1CtbtkPWwvyURTcmQk/edit?gid=607651438#gid=607651438'
OUTPUT_DIR = 'csv_files' #used only if writing to disk
SPREADSHEET_DOWNLOAD_TIMEOUT = 60  # Timeout in seconds for downloading spreadsheets
SPREADSHEET_FAILURE_SLEEP = 1      # Sleep duration after failed spreadsheet download (seconds)
SPREADSHEET_SUCCESS_SLEEP = 0.1    # Sleep duration after successful spreadsheet processing (seconds)
MAX_DOWNLOAD_WORKERS = 20           # Maximum concurrent spreadsheet downloads

# Column name mappings (tracker column -> output field)
COLUMN_MAPPING = {
    'ID': 'dialogue_id',
    'Dialogue Name / Brief Description': 'name',
    'Week': 'week',
    'Team': 'team',
    'Intervention Topic': 'topic',
    'Project Assistant': 'author_name',
    'Dialogue Sheet': 'dialogue_sheet_url',  # URL, not content
    'Tab Name (if applicable)': 'tab_name',
    'Date Added': 'date_added',
    'Meets basic requirements': 'meets_basic_requirements',
    'Reviewed?': 'reviewed_status',
    'Basic Reviewer': 'basic_reviewer',
    'Advanced Review (Staff)': 'advanced_reviewer',
    'Date of Most Recent Review': 'date_of_most_recent_review',
    'Review Comments': 'review_comments',
    'Project Assistant Making Edits': 'project_assistant_making_edits',
    'Due Date for Edits:': 'due_date_for_edits',
    'Changes Made': 'changes_made',
    'Second Review?': 'second_review',
    'Ready for Production?': 'production_status',
    'DialogFlow Team Member': 'dialogflow_team_member',
    'Notes From Production Team; Please Tag Anastasia Bryan': 'notes_from_production_team',
    'Notes:': 'notes',
}

COL_PRODUCTION = 'Ready for Production?'
COL_SHEET_URL = 'Dialogue Sheet'
COL_TAB_NAME = 'Tab Name (if applicable)'
COL_DIALOGUE_NAME = 'Dialogue Name / Brief Description'

SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets.readonly',
    'https://www.googleapis.com/auth/drive.readonly'
]

def get_credentials_dict(private_key_override=None):
    """Construct credentials dictionary from environment variables and hardcoded config"""
    private_key = private_key_override or os.getenv('GOOGLE_PRIVATE_KEY')
    if not private_key:
        raise ValueError("GOOGLE_PRIVATE_KEY not found in environment variables and no override provided")
    
    # Fix newlines in private key if they are escaped
    private_key = private_key.replace('\\n', '\n')
    
    return {
        "type": "service_account",
        "project_id": "dartmouth-flourishing-project",
        "private_key_id": "33c956081f75cb659f9d5a09ecb2d3561d8a9424",
        "private_key": private_key,
        "client_email": "sheets-reader@dartmouth-flourishing-project.iam.gserviceaccount.com",
        "client_id": "107188174150171631911",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/sheets-reader%40dartmouth-flourishing-project.iam.gserviceaccount.com",
        "universe_domain": "googleapis.com"
    }

# --- Monkey patch to read hyperlinks from Excel ---
def _convert_cell(self, cell):
    from openpyxl.cell.cell import TYPE_ERROR, TYPE_NUMERIC
    
    if cell.hyperlink and cell.hyperlink.target:
        return f'{cell.value}|||{cell.hyperlink.target}'
    
    if cell.value is None:
        return ""
    elif cell.data_type == TYPE_ERROR:
        return np.nan
    elif cell.data_type == TYPE_NUMERIC:
        val = int(cell.value)
        if val == cell.value:
            return val
        return float(cell.value)
    return cell.value

def load_workbook(self, filepath_or_buffer, engine_kwargs):
    from openpyxl import load_workbook
    default_kwargs = {"read_only": False, "data_only": True, "keep_links": False}
    kwargs = default_kwargs.copy()
    kwargs.update(engine_kwargs)
    return load_workbook(filepath_or_buffer, **kwargs)

OpenpyxlReader._convert_cell = _convert_cell
OpenpyxlReader.load_workbook = load_workbook
# ------------------------------------------------

def extract_sheet_url_from_formula(cell_value) -> str:
    """Extract Google Sheets URL from Excel formula or hyperlink"""
    if pd.isna(cell_value):
        return None
    
    cell_str = str(cell_value)
    
    # Pattern 0: Monkey-patched hyperlink (Value|||URL)
    if '|||' in cell_str:
        parts = cell_str.split('|||')
        for part in parts:
            if 'docs.google.com' in part:
                return part.strip()
    
    # Pattern 1: HYPERLINK formula
    hyperlink_match = re.search(r'HYPERLINK\("([^"]+)"', cell_str)
    if hyperlink_match:
        return hyperlink_match.group(1)
    
    # Pattern 2: Direct URL
    url_match = re.search(r'https://docs\.google\.com/spreadsheets(?:/u/\d+)?/d/([a-zA-Z0-9-_]+)', cell_str)
    if url_match:
        if cell_str.strip().startswith('http'):
            return cell_str.strip()
        return url_match.group(0)
    
    return None

def parse_spreadsheet_url(url):
    """Extract spreadsheet ID from URL."""
    if not url:
        return None
    match = re.search(r'/spreadsheets(?:/u/\d+)?/d/([a-zA-Z0-9-_]+)', url)
    return match.group(1) if match else None

def _get_auth_token(private_key_override=None):
    """Get a valid OAuth token for API requests."""
    creds_dict = get_credentials_dict(private_key_override)
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    creds.refresh(Request())
    return creds.token

def _download_spreadsheet_as_xlsx(session, spreadsheet_id, token, max_retries=5):
    """Download entire spreadsheet as XLSX bytes using export URL.
    
    Args:
        session: requests.Session object
        spreadsheet_id: Google Sheets spreadsheet ID
        token: OAuth token
        max_retries: Maximum number of retry attempts for rate limiting
    
    Returns:
        tuple: (xlsx_bytes, error_message) - bytes is None on failure
    """
    export_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=xlsx"
    headers = {'Authorization': f'Bearer {token}'}
    
    for attempt in range(max_retries):
        try:
            response = session.get(export_url, headers=headers, timeout=SPREADSHEET_DOWNLOAD_TIMEOUT)
            response.raise_for_status()
            return response.content, None
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 429:
                if attempt < max_retries - 1:
                    # Exponential backoff: 2s, 4s, 8s, 16s
                    wait_time = 2 ** (attempt + 1)
                    print(f"    ⏳ Rate limited. Waiting {wait_time}s (attempt {attempt + 1}/{max_retries})...")
                    time.sleep(wait_time)
                    continue
                return None, "Rate limited (429) - max retries exceeded"
            elif e.response.status_code == 403:
                return None, "Access denied (403)"
            elif e.response.status_code == 404:
                return None, "Spreadsheet not found (404)"
            return None, f"HTTP {e.response.status_code}"
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** (attempt + 1)
                print(f"    ⏳ Error: {e}. Retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})...")
                time.sleep(wait_time)
                continue
            return None, str(e)
    
    return None, "Max retries exceeded"

def _load_all_tabs_from_xlsx(xlsx_bytes):
    """Load all tabs from XLSX bytes into a dict of DataFrames.
    
    Returns:
        dict: {tab_name: DataFrame} or empty dict on failure
    """
    try:
        return pd.read_excel(BytesIO(xlsx_bytes), sheet_name=None, engine='openpyxl')
    except Exception as e:
        print(f"    ⚠ Failed to parse XLSX: {e}")
        return {}

def _dataframe_to_csv_string(df):
    """Convert DataFrame to CSV string."""
    csv_buffer = StringIO()
    df.to_csv(csv_buffer, index=False, encoding='utf-8')
    return csv_buffer.getvalue()

def _normalize_dialogue_id(raw_id):
    """Convert dialogue ID to UUID format.
    
    - Numeric IDs (e.g., 4570 or 4570.0) become: 00000000-0000-0000-0000-000000004570
    - Empty/None generates a random UUID
    - Existing UUID strings are returned as-is
    """
    if not raw_id or (isinstance(raw_id, str) and raw_id.strip().lower() in ('', 'nan')):
        return str(uuid4())
    
    # Handle numeric values (int or float like 4570.0)
    try:
        num = int(float(raw_id))
        # Format as UUID with number padded to 12 digits at the end
        padded = str(num).zfill(12)
        return f"00000000-0000-0000-0000-{padded}"
    except (ValueError, TypeError):
        pass
    
    # Check if already a valid UUID format
    raw_str = str(raw_id).strip()
    if len(raw_str) == 36 and raw_str.count('-') == 4:
        return raw_str
    
    # For other strings, generate deterministic UUID
    return str(uuid5(NAMESPACE_DNS, raw_str))

def _extract_dialogue_metadata(row):
    """Extract dialogue metadata from a tracker row."""
    metadata = {}
    for tracker_col, output_field in COLUMN_MAPPING.items():
        value = row.get(tracker_col, '')
        if pd.isna(value):
            value = ''
        else:
            value = str(value).strip()
            if '|||' in value and output_field != 'dialogue_sheet_url':
                value = value.split('|||')[0].strip()
        metadata[output_field] = value
    
    # Normalize dialogue_id to UUID format
    metadata['dialogue_id'] = _normalize_dialogue_id(metadata.get('dialogue_id', ''))
    
    metadata['dialogue_sheet'] = None
    del metadata['dialogue_sheet_url']
    return metadata

def download_tracker(tracker_url, private_key_override=None):
    """Download the tracker spreadsheet as XLSX bytes using API."""
    print("="*70)
    print("📥 Fetching Tracker Spreadsheet")
    print("="*70)
    
    try:
        token = _get_auth_token(private_key_override)
        spreadsheet_id = parse_spreadsheet_url(tracker_url)
        if not spreadsheet_id:
            print("❌ Could not parse tracker URL")
            return None

        export_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=xlsx"
        print(f"Downloading from: {export_url[:60]}...")
        
        headers = {'Authorization': f'Bearer {token}'}
        response = requests.get(export_url, headers=headers, timeout=SPREADSHEET_DOWNLOAD_TIMEOUT)
        response.raise_for_status()
        
        print(f"✓ Tracker downloaded ({len(response.content):,} bytes)\n")
        return response.content
    except Exception as e:
        print(f"❌ Failed to download tracker: {e}")
        return None

def print_summary(successful, failed_items, output_dir=None):
    """Print execution summary and instructions for failed items"""
    print(f"\n{'='*70}\n📊 DOWNLOAD SUMMARY\n{'='*70}\n")
    print(f"✓ Successfully downloaded: {successful}")
    print(f"✗ Failed/Skipped: {len(failed_items)}")
    if output_dir:
        print(f"📁 Output directory: {output_dir}/")
    print()
    
    if failed_items:
        print("⚠ FAILED DOWNLOADS - ACTION REQUIRED:")
        try:
            creds_dict = get_credentials_dict()
            email = creds_dict.get('client_email', 'SERVICE_ACCOUNT_EMAIL')
            print(f"Ensure service account '{email}' has access to these sheets:\n")
        except:
            pass
        for item in failed_items:
            print(f"  ✗ {item['name']} ({item['reason']})")
            if item.get('url'):
                match = re.search(r'/d/([a-zA-Z0-9-_]+)', item['url'])
                link = f"https://docs.google.com/spreadsheets/d/{match.group(1)}/edit" if match else item['url']
                print(f"    Share Link: {link}\n")

def write_dialogues_to_disk(dialogues, output_dir=None):
    """Write dialogues to disk as individual CSV files and a metadata JSON."""
    if not dialogues:
        print("No dialogues to write.")
        return
    if output_dir is None:
        output_dir = OUTPUT_DIR
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    print(f"\n💾 Writing {len(dialogues)} dialogues to disk...")
    
    # Write individual CSV files
    for dialogue in dialogues:
        name = dialogue.get('name') or dialogue.get('dialogue_id') or 'unknown'
        safe_name = re.sub(r'[^\w\s-]', '', name)
        safe_name = re.sub(r'[-\s]+', '_', safe_name)
        filename = f"{safe_name[:100]}.csv"
        filepath = os.path.join(output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8-sig') as f:
            f.write(dialogue['dialogue_sheet'])
    
    # Write metadata JSON (without dialogue_sheet content for readability)
    metadata_list = []
    for d in dialogues:
        meta = {k: v for k, v in d.items() if k != 'dialogue_sheet'}
        metadata_list.append(meta)
    
    metadata_path = os.path.join(output_dir, 'dialogues_metadata.json')
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata_list, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Files written to: {output_dir}/")
    print(f"✓ Metadata saved to: {metadata_path}\n")

def _normalize_tab_name(name):
    """Normalize tab name by removing Excel-invalid characters.
    
    Excel doesn't allow: : / \\ ? * [ ] '
    These get stripped/replaced when exporting from Google Sheets to XLSX.
    """
    if not name:
        return name
    return re.sub(r"[:/\\?*\[\]']", '', str(name)).strip()

def _find_matching_tab(tab_name, tabs_dict):
    """Find matching tab using multiple strategies (exact, case-insensitive, normalized, truncated, prefix)."""
    if not tab_name or not tabs_dict:
        return None
    
    tab_name = str(tab_name).strip()
    if tab_name.lower() == 'nan' or not tab_name:
        return None
    
    available_tabs = list(tabs_dict.keys())
    
    # 1. Exact match
    if tab_name in tabs_dict:
        return tab_name
    
    # Precompute normalized/truncated versions
    tab_name_lower = tab_name.lower()
    normalized = _normalize_tab_name(tab_name)
    normalized_lower = normalized.lower()
    truncated_lower = tab_name[:31].lower()
    normalized_truncated = normalized[:31].lower()
    
    for actual_tab in available_tabs:
        actual_lower = actual_tab.lower()
        actual_normalized = _normalize_tab_name(actual_tab).lower()
        
        # 2. Case-insensitive match
        if actual_lower == tab_name_lower:
            return actual_tab
        
        # 3. Normalized match
        if actual_normalized == normalized_lower:
            return actual_tab
        
        # 4-5. Truncated matches
        if actual_lower == truncated_lower:
            return actual_tab
        
        # 6. Normalized + truncated
        if actual_normalized == normalized_truncated or actual_normalized[:31] == normalized_truncated:
            return actual_tab
        
        # 7. Prefix match
        if (actual_lower.startswith(truncated_lower) or truncated_lower.startswith(actual_lower) or
            actual_normalized.startswith(normalized_truncated) or normalized_truncated.startswith(actual_normalized)):
            return actual_tab
    
    return None

# Thread-safe printing
_print_lock = Lock()
_progress_counter = 0

def _thread_safe_print_with_progress(total, lines):
    """Print with thread synchronization and atomic progress increment."""
    global _progress_counter
    with _print_lock:
        _progress_counter += 1
        print(f"[{_progress_counter}/{total}] " + '\n'.join(lines))

def _reset_progress():
    """Reset the progress counter."""
    global _progress_counter
    with _print_lock:
        _progress_counter = 0

def _process_single_spreadsheet(args):
    """Process a single spreadsheet and return dialogues and failures.
    
    Args:
        args: tuple of (spreadsheet_id, row_list, token, total_spreadsheets)
    
    Returns:
        tuple: (dialogues_list, failed_items_list)
    """
    spreadsheet_id, row_list, token, total_spreadsheets = args
    
    dialogues = []
    failed_items = []
    
    sample_url = row_list[0][1]['_parsed_url']
    
    # Create a session for this thread
    session = requests.Session()
    
    # Collect output lines to print atomically
    output_lines = []
    
    try:
        # Download the entire spreadsheet once
        xlsx_bytes, error = _download_spreadsheet_as_xlsx(session, spreadsheet_id, token)
        
        # First line: spreadsheet info (will be prefixed with progress)
        output_lines.append(f"Spreadsheet: {spreadsheet_id[:20]}... ({len(row_list)} tabs)")
        
        if xlsx_bytes is None:
            output_lines.append(f"  ✗ Download failed: {error}")
            for idx, row in row_list:
                name = row.get(COL_TAB_NAME) or row.get(COL_DIALOGUE_NAME) or 'Unknown'
                failed_items.append({'name': name, 'reason': error, 'url': sample_url})
            _thread_safe_print_with_progress(total_spreadsheets, output_lines)
            return dialogues, failed_items
        
        output_lines.append(f"  ✓ Downloaded ({len(xlsx_bytes):,} bytes)")
        
        # Load all tabs into memory
        tabs_dict = _load_all_tabs_from_xlsx(xlsx_bytes)
        if not tabs_dict:
            output_lines.append(f"  ✗ Failed to parse spreadsheet")
            for idx, row in row_list:
                name = row.get(COL_TAB_NAME) or row.get(COL_DIALOGUE_NAME) or 'Unknown'
                failed_items.append({'name': name, 'reason': 'XLSX parse error', 'url': sample_url})
            _thread_safe_print_with_progress(total_spreadsheets, output_lines)
            return dialogues, failed_items
        
        available_tabs = list(tabs_dict.keys())
        
        # Extract each required tab
        for idx, row in row_list:
            dialogue = _extract_dialogue_metadata(row)
            tab_name = dialogue['tab_name']
            display_name = tab_name if tab_name else dialogue['name']
            
            # Use smart matching to find the tab
            target_tab = _find_matching_tab(tab_name, tabs_dict)
            
            # If no tab specified, use first tab
            if target_tab is None and (not tab_name or tab_name.lower() == 'nan' or not tab_name.strip()):
                target_tab = available_tabs[0] if available_tabs else None
            
            if target_tab and target_tab in tabs_dict:
                df_tab = tabs_dict[target_tab]
                dialogue['dialogue_sheet'] = _dataframe_to_csv_string(df_tab)
                dialogues.append(dialogue)
                # Show if we matched via truncation
                match_note = "" if tab_name == target_tab else f" [matched: '{target_tab}']"
                output_lines.append(f"    ✓ {display_name}{match_note}")
            else:
                # Show all available tabs for easier debugging
                output_lines.append(f"    ✗ {display_name}: Tab '{tab_name}' not found")
                output_lines.append(f"      Available tabs ({len(available_tabs)}):")
                for t in available_tabs:
                    output_lines.append(f"        - '{t}'")
                reason = f"Tab '{tab_name}' not found"
                failed_items.append({'name': display_name, 'reason': reason, 'url': sample_url})
    finally:
        session.close()
    
    _thread_safe_print_with_progress(total_spreadsheets, output_lines)
    return dialogues, failed_items

def _process_tracker_and_download_sheets(tracker_data, filter_production_only=True, private_key_override=None, max_workers=None):
    """Process tracker and download sheets using batched group-by-spreadsheet strategy.
    
    Args:
        tracker_data: Raw tracker spreadsheet bytes
        filter_production_only: If True, only process items marked for production
        private_key_override: Optional Google service account private key
        max_workers: Optional maximum number of concurrent download workers (default: MAX_DOWNLOAD_WORKERS)
    """
    print("="*70)
    print("Google Sheets Production Export Tool (Batched Strategy)")
    print("="*70 + "\n")
    
    # 1. Read Tracker
    print(f"📖 Reading tracker...")
    try:
        df = pd.read_excel(BytesIO(tracker_data), engine='openpyxl')
        print(f"✓ Loaded {len(df)} rows\n")
    except Exception as e:
        print(f"❌ Error reading tracker: {e}")
        return []

    # 2. Validate Columns
    required_cols = [COL_PRODUCTION, COL_SHEET_URL]
    if not all(col in df.columns for col in required_cols):
        print(f"❌ Required columns not found in Tracker Sheet! Need: {required_cols}")
        return []
    
    # 3. Filter Items
    if filter_production_only:
        print(f"🔍 Filtering for production items...")
        filter_str = 'Needs to be put into product'
        items = df[df[COL_PRODUCTION].astype(str).str.contains(filter_str, case=False, na=False)].copy()
        print(f"✓ Found {len(items)} items marked for production\n")
    else:
        print(f"🔍 Including all items...")
        items = df.copy()
        print(f"✓ Found {len(items)} total items\n")
    
    if len(items) == 0:
        return []
    
    # 4. Extract URLs and group by spreadsheet ID
    print(f"📊 Grouping items by spreadsheet...")
    items['_parsed_url'] = items[COL_SHEET_URL].apply(extract_sheet_url_from_formula)
    items['_spreadsheet_id'] = items['_parsed_url'].apply(lambda u: parse_spreadsheet_url(u) if u else None)
    
    # Group rows by spreadsheet ID
    groups = defaultdict(list)
    no_url_items = []
    for idx, row in items.iterrows():
        sid = row['_spreadsheet_id']
        if sid:
            groups[sid].append((idx, row))
        else:
            no_url_items.append(row)
    
    print(f"✓ Found {len(groups)} unique spreadsheets for {len(items) - len(no_url_items)} items")
    if no_url_items:
        print(f"⚠ {len(no_url_items)} items have no valid URL\n")
    else:
        print()
    
    # 5. Get auth token and create session
    print("🔑 Authenticating...")
    try:
        token = _get_auth_token(private_key_override)
        print("✓ Authenticated\n")
    except Exception as e:
        print(f"❌ Authentication error: {e}")
        return []
    
    # 6. Download and process each spreadsheet (with threading)
    workers = max_workers if max_workers is not None else MAX_DOWNLOAD_WORKERS
    print(f"{'='*70}\n📥 Downloading {len(groups)} spreadsheets (threaded, max {workers} workers)...\n{'='*70}\n")
    
    dialogues = []
    failed_items = []
    
    # Track failed items without URLs
    for row in no_url_items:
        name = row.get(COL_TAB_NAME) or row.get(COL_DIALOGUE_NAME) or 'Unknown'
        failed_items.append({'name': name, 'reason': 'No valid URL', 'url': None})
    
    # Prepare tasks for thread pool
    total_spreadsheets = len(groups)
    _reset_progress()  # Reset counter before starting
    tasks = [
        (spreadsheet_id, row_list, token, total_spreadsheets)
        for spreadsheet_id, row_list in groups.items()
    ]
    
    # Execute downloads in parallel
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(_process_single_spreadsheet, task): task[0] for task in tasks}
        
        for future in as_completed(futures):
            spreadsheet_id = futures[future]
            try:
                batch_dialogues, batch_failures = future.result()
                dialogues.extend(batch_dialogues)
                failed_items.extend(batch_failures)
            except Exception as e:
                print(f"  ✗ Unexpected error processing {spreadsheet_id[:20]}...: {e}")
                # Find the task to get row_list for failure tracking
                for task in tasks:
                    if task[0] == spreadsheet_id:
                        for idx, row in task[1]:
                            name = row.get(COL_TAB_NAME) or row.get(COL_DIALOGUE_NAME) or 'Unknown'
                            failed_items.append({'name': name, 'reason': str(e), 'url': None})
                        break
    
    # 7. Summary
    print_summary(len(dialogues), failed_items)
    
    return dialogues

def fetch_csvs(filter_production_only=False, service_account_key=None, max_workers=None) -> list:
    """Main interface to fetch all production CSVs.

    Args:
        filter_production_only: If True, only download items marked for production.
                               If False, download all items with valid URLs.
        service_account_key: Optional service account private key string. If provided,
                             this key will be used instead of reading GOOGLE_PRIVATE_KEY
                             from the environment/.env.
        max_workers: Optional maximum number of concurrent download workers. 
                    Defaults to MAX_DOWNLOAD_WORKERS (20). Use lower values (e.g., 3)
                    for resource-constrained environments like Render.
    Returns:
        list: Array of dialogue dicts with metadata and CSV content
    """
    tracker_bytes = download_tracker(TRACKER_URL, service_account_key)
    if tracker_bytes is None:
        print("❌ Aborting due to tracker download failure.")
        return []
    return _process_tracker_and_download_sheets(tracker_bytes, filter_production_only, service_account_key, max_workers)

def main():
    print("\n📋 REQUIREMENTS:")
    print("="*70)
    print(f"1. Tracker URL:  {TRACKER_URL}")
    print(f"2. Environment:  .env file with GOOGLE_PRIVATE_KEY")
    print("="*70 + "\n")
    
    if not os.path.exists('.env') and not os.getenv('GOOGLE_PRIVATE_KEY'):
        print(f"❌ .env file not found or GOOGLE_PRIVATE_KEY not set!")
        return
    
    dialogues = fetch_csvs()
    if dialogues:
        write_dialogues_to_disk(dialogues)
    print(f"\n📊 Total dialogues fetched: {len(dialogues)}")

if __name__ == "__main__":
    main()