from app.services.fetch_csvs import fetch_csvs
import requests
from dotenv import load_dotenv
import os
import sys
from concurrent.futures import ThreadPoolExecutor
import firebase_admin
from firebase_admin import credentials, auth
import time


load_dotenv()

THREAD_COUNT = 30
BASE_BACKEND_URL = os.getenv("BASE_BACKEND_URL", "").strip()
FIREBASE_SERVICE_ACCOUNT_PATH = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH", "").strip()
FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY", "").strip()

if not BASE_BACKEND_URL:
    sys.exit("ERROR: BASE_BACKEND_URL not set. Add BASE_BACKEND_URL=\"URL\" to your .env or environment variables.")

if not FIREBASE_SERVICE_ACCOUNT_PATH:
    sys.exit("ERROR: FIREBASE_SERVICE_ACCOUNT_PATH not set. Add FIREBASE_SERVICE_ACCOUNT_PATH=\"path/to/service-account.json\" to your .env or environment variables.")

if not os.path.exists(FIREBASE_SERVICE_ACCOUNT_PATH):
    sys.exit(f"ERROR: Firebase service account file not found at: {FIREBASE_SERVICE_ACCOUNT_PATH}")

if not FIREBASE_API_KEY:
    sys.exit("ERROR: FIREBASE_API_KEY not set. This is required to exchange custom tokens for ID tokens.\n"
             "Find it in Firebase Console > Project Settings > General > Web API Key")

# Initialize Firebase Admin SDK
try:
    cred = credentials.Certificate(FIREBASE_SERVICE_ACCOUNT_PATH)
    firebase_admin.initialize_app(cred)
    print("✓ Firebase Admin SDK initialized")
except ValueError as e:
    if "already exists" not in str(e):
        sys.exit(f"ERROR: Failed to initialize Firebase: {e}")

def get_firebase_id_token(uid: str = "upload_script_user") -> str:
    """
    Create a Firebase custom token and exchange it for an ID token.
    This ID token is what the backend expects in the Authorization header.
    """
    try:
        # Read service account email from the JSON file
        import json
        with open(FIREBASE_SERVICE_ACCOUNT_PATH, 'r') as f:
            service_account_data = json.load(f)
        
        service_account_email = service_account_data.get('client_email')
        
        # Step 1: Create custom token with custom claims (email, name)
        additional_claims = {
            'email': service_account_email,
            'name': 'Upload Script Service Account',
        }
        
        custom_token = auth.create_custom_token(uid, additional_claims)
        custom_token_str = custom_token.decode('utf-8')
        print(f"✓ Created custom token for uid: {uid}")
        print(f"  Email claim: {service_account_email}")
        
        # Step 2: Exchange custom token for ID token via Firebase Auth REST API
        exchange_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithCustomToken?key={FIREBASE_API_KEY}"
        payload = {
            "token": custom_token_str,
            "returnSecureToken": True
        }
        
        response = requests.post(exchange_url, json=payload, timeout=30)
        
        if response.status_code != 200:
            error_msg = response.json().get('error', {}).get('message', response.text)
            sys.exit(f"ERROR: Failed to exchange custom token for ID token (HTTP {response.status_code}):\n{error_msg}\n"
                     f"Check that FIREBASE_API_KEY is correct.")
        
        data = response.json()
        id_token = data.get('idToken')
        
        if not id_token:
            sys.exit("ERROR: No idToken returned from Firebase Auth API.")
        
        print("✓ Successfully obtained Firebase ID token")
        return id_token
        
    except Exception as e:
        sys.exit(f"ERROR: Failed to obtain Firebase ID token: {e}")

def register_service_account_user(id_token: str, base_url: str) -> dict:
    """
    Register or login the service account user via the /users/auth/register endpoint.
    
    Args:
        id_token: Firebase ID token
        base_url: Backend base URL
        
    Returns:
        dict: Response from registration endpoint with user info
        
    Raises:
        SystemExit: If registration fails
    """
    try:
        headers = {"Authorization": f"Bearer {id_token}"}
        response = requests.post(
            f"{base_url}/api/v1/users/auth/register",
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 201:
            data = response.json()
            print(f"✓ Service account user registered: {data.get('user', {}).get('email')}")
            return data
        elif response.status_code == 200:
            data = response.json()
            print(f"✓ Service account user already registered: {data.get('user', {}).get('email')}")
            return data
        elif response.status_code == 403:
            # Domain restriction error - need to bypass for service accounts
            error_detail = response.json().get('detail', response.text)
            sys.exit(f"ERROR: Service account registration blocked (403):\n{error_detail}\n\n"
                     f"SOLUTION: Set BYPASS_DOMAIN_RESTRICTION=true in your backend .env to allow service account registration.")
        else:
            sys.exit(f"ERROR: Failed to register service account user (HTTP {response.status_code}):\n{response.text}")
            
    except requests.exceptions.RequestException as e:
        sys.exit(f"ERROR: Network error during service account registration: {e}")
    except Exception as e:
        sys.exit(f"ERROR: Failed to register service account user: {e}")

# Get Firebase ID token (this is what your backend middleware expects)
_id_token = get_firebase_id_token()

# Register the service account user (creates DB record if it doesn't exist)
print(f"\n{'='*70}")
print(f"Registering service account user...")
print(f"{'='*70}\n")
register_service_account_user(_id_token, BASE_BACKEND_URL)

headers = {"Authorization": f"Bearer {_id_token}"}

def fetch_existing_dialogues():
    """Fetch all existing dialogue names from the backend (with pagination support)."""
    try:
        all_dialogues = []
        offset = 0
        limit = 100  # Fetch 100 at a time
        
        while True:
            # Fetch with pagination parameters
            response = requests.get(
                f"{BASE_BACKEND_URL}/api/v1/dialogues",
                headers=headers,
                params={"limit": limit, "offset": offset},
                timeout=30
            )
            
            if response.status_code == 200:
                existing = response.json()
                
                # Extract dialogues list
                if isinstance(existing, dict) and 'dialogues' in existing:
                    dialogues_list = existing['dialogues']
                    total = existing.get('total', 0)
                    
                    print(f"Fetched {len(dialogues_list)} dialogues (offset {offset}, total available: {total})")
                    
                    if not dialogues_list:
                        break
                    
                    all_dialogues.extend(dialogues_list)
                    
                    # Check if we've fetched all dialogues
                    if len(all_dialogues) >= total:
                        break
                    
                    # Move to next page
                    offset += limit
                else:
                    print(f"Warning: Unexpected response format. Keys: {list(existing.keys()) if isinstance(existing, dict) else type(existing)}")
                    break
            elif response.status_code in (401, 403):
                sys.exit(f"ERROR: Authentication failed (HTTP {response.status_code}).\n"
                         f"Response: {response.text[:500]}\n"
                         f"Ensure the backend is running and FIREBASE_API_KEY is correct.")
            else:
                print(f"Warning: Could not fetch existing dialogues (HTTP {response.status_code}). Proceeding with all uploads.")
                print(f"Response: {response.text[:200]}")
                return set(), []
        
        # Track duplicates: name -> list of dialogue_ids
        from collections import defaultdict
        name_to_ids = defaultdict(list)
        
        for dialogue in all_dialogues:
            if isinstance(dialogue, dict):
                name = dialogue.get('name')
                dialogue_id = dialogue.get('dialogue_id')
                if name:
                    name_to_ids[name].append(dialogue_id)
        
        # Report duplicates
        duplicates = {name: ids for name, ids in name_to_ids.items() if len(ids) > 1}
        
        if duplicates:
            print(f"\n⚠️  DUPLICATE DIALOGUES DETECTED ⚠️")
            print(f"Found {len(duplicates)} dialogue names with multiple entries:")
            print(f"{'='*70}")
            
            sorted_duplicates = sorted(duplicates.items(), key=lambda x: len(x[1]), reverse=True)
            
            for name, ids in sorted_duplicates[:20]:  # Show top 20
                print(f"\n'{name}' appears {len(ids)} times:")
                for dialogue_id in ids:
                    print(f"  - ID: {dialogue_id}")
            
            if len(duplicates) > 20:
                print(f"\n... and {len(duplicates) - 20} more duplicate names")
            
            print(f"\n{'='*70}")
            print(f"Total database records: {len(all_dialogues)}")
            print(f"Unique dialogue names: {len(name_to_ids)}")
            print(f"Duplicate entries: {len(all_dialogues) - len(name_to_ids)}")
            print(f"{'='*70}\n")
        
        # Return unique names as a set
        unique_names = set(name_to_ids.keys())
        return unique_names, list(duplicates.keys())
        
    except requests.exceptions.RequestException as e:
        print(f"Warning: Network error fetching existing dialogues: {e}. Proceeding with all uploads.")
        return set(), []
    except Exception as e:
        print(f"Warning: Error fetching existing dialogues: {e}. Proceeding with all uploads.")
        import traceback
        traceback.print_exc()
        return set(), []

def upload_dialogue(dialogue):
    max_retries = 3
    timeout = 120  # Increased from 60 to 120 seconds
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                f"{BASE_BACKEND_URL}/api/v1/dialogues",
                json=dialogue,
                headers=headers,
                timeout=timeout
            )
            if response.status_code in (200, 201):
                print(f"✓ Uploaded: {dialogue.get('name')} (HTTP {response.status_code})")
                return response
            elif response.status_code in (401, 403):
                print(f"✗ Auth failed for '{dialogue.get('name')}' (HTTP {response.status_code}): {response.text[:200]}")
                return response
            else:
                print(f"✗ Failed: {dialogue.get('name')} (HTTP {response.status_code}): {response.text[:200]}")
                return response
        except requests.exceptions.Timeout as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                print(f"⏱️  Timeout uploading '{dialogue.get('name')}' (attempt {attempt + 1}/{max_retries}). Retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                print(f"✗ Timeout uploading '{dialogue.get('name')}' after {max_retries} attempts: {e}")
                return None
        except requests.exceptions.RequestException as e:
            print(f"✗ Network error uploading '{dialogue.get('name')}': {e}")
            return None
    
    return None

print(f"\n{'='*70}")
print(f"Fetching existing dialogues from backend...")
print(f"{'='*70}\n")

existing_names, duplicate_names = fetch_existing_dialogues()
print(f"✓ Found {len(existing_names)} unique dialogue names\n")

dialogues = fetch_csvs()

# Filter out dialogues that already exist
dialogues_to_upload = [d for d in dialogues if d.get('name') not in existing_names]
skipped_count = len(dialogues) - len(dialogues_to_upload)

print(f"{'='*70}")
print(f"Upload Summary:")
print(f"  Total dialogues fetched: {len(dialogues)}")
print(f"  Already exist (skipping): {skipped_count}")
print(f"  New dialogues to upload: {len(dialogues_to_upload)}")
print(f"{'='*70}\n")

if dialogues_to_upload:
    print(f"Starting upload with {THREAD_COUNT} threads...\n")
    with ThreadPoolExecutor(max_workers=THREAD_COUNT) as executor:
        executor.map(upload_dialogue, dialogues_to_upload)
    print(f"\n{'='*70}")
    print("Upload complete!")
    print(f"{'='*70}\n")
else:
    print("No new dialogues to upload.\n")
