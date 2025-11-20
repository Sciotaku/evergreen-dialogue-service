import json
import requests
import os
from google.oauth2 import service_account
from google.auth.transport.requests import Request

# Load service account from local file
# Place service-account.json at the root of the project (it's in .gitignore)
SERVICE_ACCOUNT_FILE = "./service-account.json"

# Your Firebase project ID
PROJECT_ID = "dartmouth-flourishing-project"

SCOPES = ["https://www.googleapis.com/auth/firebase.messaging"]

def _get_access_token():
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        raise ValueError(f"Service account file not found: {SERVICE_ACCOUNT_FILE}")
    
    # Load credentials from local JSON file
    credentials = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=SCOPES
    )
    credentials.refresh(Request())
    return credentials.token


def send_fcm_v1(token, title, body, data=None):
    url = f"https://fcm.googleapis.com/v1/projects/{PROJECT_ID}/messages:send"
    access_token = _get_access_token()

    message = {
        "message": {
            "token": token,
            "notification": {
                "title": title,
                "body": body,
            },
            "data": data or {}
        }
    }

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; UTF-8",
    }

    response = requests.post(url, headers=headers, json=message)
    return response.json()
