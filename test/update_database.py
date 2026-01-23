import json
import os
import sys
import requests
# Ensure project root is on sys.path so the 'app' package can be imported
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from dotenv import load_dotenv
from app.services.fetch_csvs import fetch_csvs

load_dotenv()

# Minimal configuration
BASE_BACKEND_URL = os.getenv("BASE_BACKEND_URL", "").strip()
FIREBASE_SERVICE_ACCOUNT_PATH = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH", "").strip()
FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY", "").strip()
THREAD_COUNT = int(os.getenv("THREAD_COUNT", "6"))

if not BASE_BACKEND_URL or not FIREBASE_SERVICE_ACCOUNT_PATH or not FIREBASE_API_KEY:
    sys.exit("ERROR: Set BASE_BACKEND_URL, FIREBASE_SERVICE_ACCOUNT_PATH and FIREBASE_API_KEY in .env")

# -------------------------
# Auth helpers (service account -> ID token)
# -------------------------
import firebase_admin
from firebase_admin import credentials, auth

def get_firebase_id_token(uid: str = "upload_script_user"):
    # Initialize once
    try:
        cred = credentials.Certificate(FIREBASE_SERVICE_ACCOUNT_PATH)
        firebase_admin.initialize_app(cred)
    except ValueError:
        pass
    with open(FIREBASE_SERVICE_ACCOUNT_PATH, "r") as f:
        sa = json.load(f)
    sa_email = sa.get("client_email")
    # create custom token with email claim so backend can read email
    custom_token = auth.create_custom_token(uid, {"email": sa_email, "name": "Upload Script"})
    token_str = custom_token.decode("utf-8")
    exchange_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithCustomToken?key={FIREBASE_API_KEY}"
    resp = requests.post(exchange_url, json={"token": token_str, "returnSecureToken": True}, timeout=30)
    if resp.status_code != 200:
        sys.exit(f"ERROR: Failed to obtain ID token: {resp.status_code} {resp.text}")
    return resp.json()["idToken"]

def register_service_account_user(id_token: str):
    headers = {"Authorization": f"Bearer {id_token}"}
    resp = requests.post(f"{BASE_BACKEND_URL}/api/v1/users/auth/register", headers=headers, timeout=30)
    if resp.status_code in (200, 201):
        return
    # Treat "user already exists" (400) as non-fatal
    if resp.status_code == 400:
        try:
            body = resp.json()
            detail = body.get("detail", "") or ""
        except Exception:
            detail = resp.text or ""
        if "already exists" in detail.lower():
            print(f"Notice: {detail} — proceeding")
            return
    if resp.status_code == 403:
        sys.exit("ERROR: Service account registration blocked (403). Consider SERVICE_ACCOUNT_WHITELIST or BYPASS_DOMAIN_RESTRICTION.")
    sys.exit(f"ERROR: Failed to register service account user: {resp.status_code} {resp.text}")

# -------------------------
# Fetch existing dialogues (pagination)
# -------------------------
def fetch_all_dialogues(headers):
    all_dialogues = []
    offset = 0
    limit = 100
    while True:
        resp = requests.get(f"{BASE_BACKEND_URL}/api/v1/dialogues", headers=headers, params={"limit": limit, "offset": offset}, timeout=30)
        if resp.status_code != 200:
            raise RuntimeError(f"Failed fetching dialogues: {resp.status_code} {resp.text}")
        data = resp.json()
        page = data.get("dialogues", [])
        total = data.get("total", None)
        all_dialogues.extend(page)
        if not page or (total is not None and len(all_dialogues) >= total):
            break
        offset += limit
    return all_dialogues

# -------------------------
# Core update logic (improved matching)
# -------------------------
def normalize_name(name: str) -> str:
    if not name:
        return ""
    return " ".join(str(name).strip().lower().split())

def prepare_maps(existing_dialogues):
    """
    Build:
     - id_map: dialogue_id -> record
     - name_map: normalized_name -> list of records (preserve order returned)
    """
    id_map = {}
    name_map = {}
    for d in existing_dialogues:
        did = d.get("dialogue_id")
        name = d.get("name") or ""
        nname = normalize_name(name)
        if did:
            id_map[did] = d
        if nname:
            name_map.setdefault(nname, []).append(d)
    return id_map, name_map

def choose_canonical_by_rules(name, records):
    """
    Choose canonical record among records with the same normalized name.
    Rules:
      1) Prefer record with numeric-style padded ID (legacy)
      2) Prefer record with earliest date_added (if available)
      3) Fallback to first record
    """
    # 1) numeric-style id (ends with 12 digits)
    numeric = []
    for r in records:
        did = r.get("dialogue_id") or ""
        if len(did) == 36 and did.split("-")[-1].isdigit() and len(did.split("-")[-1]) == 12:
            numeric.append(r)
    if numeric:
        numeric.sort(key=lambda r: (r.get("date_added") or "") )
        return numeric[0]
    # 2) earliest date_added
    with_dates = []
    for r in records:
        da = r.get("date_added") or ""
        with_dates.append((da, r))
    with_dates.sort(key=lambda x: x[0])
    if with_dates and with_dates[0][0]:
        return with_dates[0][1]
    # fallback
    return records[0]

def put_dialogue(dialogue_id, payload, headers):
    url = f"{BASE_BACKEND_URL}/api/v1/dialogues/{dialogue_id}"
    try:
        resp = requests.put(url, json=payload, headers=headers, timeout=180)  # Increased to 3 minutes for AI processing
        return resp
    except requests.Timeout:
        print(f"  TIMEOUT after 180s for PUT {dialogue_id}")
        return None
    except Exception as e:
        print(f"  ERROR in PUT {dialogue_id}: {str(e)}")
        return None

def post_dialogue(payload, headers):
    url = f"{BASE_BACKEND_URL}/api/v1/dialogues"
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=180)  # Increased to 3 minutes for AI processing
        return resp
    except requests.Timeout:
        print(f"  TIMEOUT after 180s for POST")
        return None
    except Exception as e:
        print(f"  ERROR in POST: {str(e)}")
        return None

def sheets_equal(a, b):
    """Simple normalized equality for dialogue_sheet strings"""
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return a.strip() == b.strip()

def process_one(dialogue, id_map, name_map, headers, results):
    """
    Improved matching:
      - check id_map
      - else check normalized name in name_map (choose canonical if multiple)
      - update existing record if sheet differs, else skip
      - create new when no match
    """
    did = dialogue.get("dialogue_id")
    name_raw = dialogue.get("name") or ""
    nname = normalize_name(name_raw)
    sheet = dialogue.get("dialogue_sheet")

    target = None
    target_id = None

    # 1) exact id match
    if did and did in id_map:
        target = id_map[did]
        target_id = did
        match_reason = "id"
    # 2) normalized name match
    elif nname and nname in name_map:
        candidates = name_map[nname]
        canonical = choose_canonical_by_rules(nname, candidates)
        target = canonical
        target_id = canonical.get("dialogue_id")
        match_reason = "name"
    else:
        match_reason = None

    if target:
        existing_sheet = target.get("dialogue_sheet")
        if sheets_equal(existing_sheet, sheet):
            results["skipped"].append((name_raw, target_id, match_reason))
            print(f"SKIP (unchanged) - '{name_raw}' matched by {match_reason} -> {target_id}")
            return
        # Update existing record (use target_id)
        resp = put_dialogue(target_id, dialogue, headers)
        if resp and resp.status_code in (200, 201):
            results["updated"].append(target_id)
            print(f"UPDATE - '{name_raw}' matched by {match_reason} -> {target_id}")
            return
        else:
            error_detail = ""
            if resp:
                try:
                    error_detail = resp.json().get("detail", resp.text)
                except:
                    error_detail = resp.text[:200]  # First 200 chars
            results["failed"].append((name_raw, target_id, resp.status_code if resp else "no-response", error_detail))
            print(f"FAIL UPDATE - '{name_raw}' -> {target_id} - {resp.status_code if resp else 'no-response'}")
            if error_detail:
                print(f"  Error: {error_detail[:300]}")  # Print first 300 chars of error
            return

    # No match: create new
    resp = post_dialogue(dialogue, headers)
    if resp and resp.status_code in (200, 201):
        created_id = None
        try:
            created_id = resp.json().get("dialogue_id")
        except Exception:
            created_id = None
        results["created"].append(created_id or dialogue.get("name"))
        print(f"CREATE - '{name_raw}'")
    else:
        error_detail = ""
        if resp:
            try:
                error_detail = resp.json().get("detail", resp.text)
            except:
                error_detail = resp.text[:200]
        results["failed"].append((name_raw, resp.status_code if resp else "no-response", error_detail))
        print(f"FAIL CREATE - '{name_raw}' - {resp.status_code if resp else 'no-response'}")
        if error_detail:
            print(f"  Error: {error_detail[:300]}")

def main():
    print("Authenticating...")
    token = get_firebase_id_token()
    headers = {"Authorization": f"Bearer {token}"}
    register_service_account_user(token)
    print("Fetching existing dialogues...")
    existing = fetch_all_dialogues(headers)
    id_map, name_map = prepare_maps(existing)
    print(f"Existing records: {len(existing)}. By id: {len(id_map)} names: {len(name_map)}")
    print("Fetching dialogues from tracker...")
    new_dialogues = fetch_csvs()
    print(f"Tracker returned {len(new_dialogues)} dialogues")
    results = {"created": [], "updated": [], "skipped": [], "failed": []}
    # Process sequentially (use threads if desired)
    for dlg in new_dialogues:
        process_one(dlg, id_map, name_map, headers, results)
    # Summary
    print("\nSummary:")
    print(f"  Created: {len(results['created'])}")
    print(f"  Updated: {len(results['updated'])}")
    print(f"  Skipped (unchanged): {len(results['skipped'])}")
    print(f"  Failed: {len(results['failed'])}")
    if results["failed"]:
        print("Failures (first 20):")
        for item in results["failed"][:20]:
            print(" ", item)

if __name__ == "__main__":
    main()
