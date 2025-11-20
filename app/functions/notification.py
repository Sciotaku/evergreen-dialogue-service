import json
import requests
import google.auth
from google.oauth2 import service_account
from google.auth.transport.requests import Request

# Path to your service account JSON
SERVICE_ACCOUNT_FILE = "service account file directory here"

# Your Firebase project ID
PROJECT_ID = "dartmouth-flourishing-project"

SCOPES = ["https://www.googleapis.com/auth/firebase.messaging"]

def _get_access_token():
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


if __name__ == "__main__":
    TEST_TOKEN = "PASTE_DEVICE_TOKEN_HERE"

    print(send_fcm_v1(
        TEST_TOKEN,
        "Hello from backend",
        "This is an FCM v1 push notification",
        data={"foo": "bar"}
    ))
