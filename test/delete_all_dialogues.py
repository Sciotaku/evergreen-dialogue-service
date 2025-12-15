import requests
from dotenv import load_dotenv
import os
import sys

load_dotenv()

BASE_BACKEND_URL = os.getenv("BASE_BACKEND_URL", "").strip()
if not BASE_BACKEND_URL:
    sys.exit("ERROR: BASE_BACKEND_URL not set. Add BASE_BACKEND_URL=\"URL\" to your .env or environment variables.")

# Get Firebase token from .env
FIREBASE_TOKEN = os.getenv("FIREBASE_ADMIN_TOKEN", "").strip()
if not FIREBASE_TOKEN:
    sys.exit("ERROR: FIREBASE_ADMIN_TOKEN not set. Add your Firebase auth token to .env")

def delete_all_dialogues():
    """Fetch all dialogues and delete them one by one"""
    print("="*70)
    print("⚠️  DELETE ALL DIALOGUES")
    print("="*70)
    
    headers = {
        "Authorization": f"Bearer {FIREBASE_TOKEN}"
    }
    
    # Confirm deletion
    confirm = input("\nThis will DELETE ALL dialogues from the database. Type 'DELETE' to confirm: ")
    if confirm != "DELETE":
        print("❌ Deletion cancelled.")
        return
    
    print("\n📥 Fetching all dialogues...")
    
    # Fetch all dialogues (with high limit to get everything)
    response = requests.get(
        f"{BASE_BACKEND_URL}/api/v1/dialogues",
        params={"limit": 1000, "offset": 0},
        headers=headers
    )
    
    if response.status_code != 200:
        print(f"❌ Failed to fetch dialogues: {response.status_code}")
        print(response.text)
        return
    
    data = response.json()
    dialogues = data.get("dialogues", [])
    total = len(dialogues)
    
    if total == 0:
        print("✓ No dialogues found in database.")
        return
    
    print(f"Found {total} dialogues to delete.\n")
    
    # Delete each dialogue
    deleted = 0
    failed = 0
    
    for idx, dialogue in enumerate(dialogues, 1):
        dialogue_id = dialogue["dialogue_id"]
        name = dialogue.get("name", "Unknown")
        
        try:
            delete_response = requests.delete(
                f"{BASE_BACKEND_URL}/api/v1/dialogues/{dialogue_id}",
                headers=headers
            )
            
            if delete_response.status_code == 204:
                deleted += 1
                print(f"[{idx}/{total}] ✓ Deleted: {name} ({dialogue_id})")
            else:
                failed += 1
                print(f"[{idx}/{total}] ✗ Failed to delete {name}: {delete_response.status_code}")
        except Exception as e:
            failed += 1
            print(f"[{idx}/{total}] ✗ Error deleting {name}: {str(e)}")
    
    print("\n" + "="*70)
    print(f"📊 SUMMARY")
    print("="*70)
    print(f"✓ Successfully deleted: {deleted}")
    print(f"✗ Failed: {failed}")
    print(f"Total: {total}")
    print("="*70 + "\n")

if __name__ == "__main__":
    delete_all_dialogues()
