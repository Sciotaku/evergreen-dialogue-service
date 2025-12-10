from fetch_csvs import fetch_csvs
import requests

BASE_API_URL = ""

dialogues = fetch_csvs()
for dialogue in dialogues:
    response = requests.post(f"http://{BASE_API_URL}/api/v1/dialogues", json=dialogue)
    print(f"Uploaded dialogue: {dialogue['name']} - Status Code: {response.status_code}")
