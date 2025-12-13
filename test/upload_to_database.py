from fetch_csvs import fetch_csvs
import requests
from dotenv import load_dotenv
import os
import sys
from concurrent.futures import ThreadPoolExecutor


load_dotenv()

THREAD_COUNT = 30
BASE_BACKEND_URL = os.getenv("BASE_BACKEND_URL", "").strip()
if not BASE_BACKEND_URL:
    sys.exit("ERROR: BASE_BACKEND_URL not set. Add BASE_BACKEND_URL\"URL\" to your .env or environment variables.")

def upload_dialogue(dialogue):
    response = requests.post(f"{BASE_BACKEND_URL}/api/v1/dialogues", json=dialogue)
    print(f"Uploaded dialogue: {dialogue['name']} - Status Code: {response.status_code}")
    return response

dialogues = fetch_csvs()
print(f"Starting to upload {len(dialogues)} dialogues, using {THREAD_COUNT} threads...")
with ThreadPoolExecutor(max_workers=THREAD_COUNT) as executor:
    executor.map(upload_dialogue, dialogues)
