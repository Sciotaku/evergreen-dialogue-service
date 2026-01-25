"""
Firebase Authentication Middleware
Verifies Firebase ID tokens and extracts user information
"""

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
import firebase_admin
from firebase_admin import auth, credentials
import os

# Global flag to track initialization
_firebase_initialized = False

def initialize_firebase():
    """
    Initialize Firebase Admin SDK (call once at startup).
    
    Supports two initialization methods:
    1. Local: Uses service-account.json file
    2. Production: Uses environment variables (FIREBASE_PRIVATE_KEY, etc.)
    """
    global _firebase_initialized
    
    if _firebase_initialized:
        return
    
    try:
        # Check if we have environment variables for production
        firebase_private_key = os.getenv('FIREBASE_PRIVATE_KEY')
        firebase_client_email = os.getenv('FIREBASE_CLIENT_EMAIL')
        firebase_project_id = os.getenv('GOOGLE_CLOUD_PROJECT')
        
        if firebase_private_key and firebase_client_email and firebase_project_id:
            # Production: Use environment variables
            # Replace literal \n with actual newlines in the private key
            private_key = firebase_private_key.replace('\\n', '\n')
            
            service_account_info = {
                "type": "service_account",
                "project_id": firebase_project_id,
                "private_key": private_key,
                "client_email": firebase_client_email,
                "token_uri": "https://oauth2.googleapis.com/token",
            }
            
            cred = credentials.Certificate(service_account_info)
            firebase_admin.initialize_app(cred)
            print(f"Firebase Admin initialized with environment variables for project: {firebase_project_id}")
        else:
            # Local: Try to use service account file if it exists
            service_account_path = os.getenv(
                'FIREBASE_SERVICE_ACCOUNT_PATH',
                'service-account.json'
            )
            
            if os.path.exists(service_account_path):
                cred = credentials.Certificate(service_account_path)
                firebase_admin.initialize_app(cred)
                print(f"Firebase Admin initialized with service account file: {service_account_path}")
            else:
                # Fallback: Use default credentials (for Cloud Run, GCP environments)
                firebase_admin.initialize_app()
                print("Firebase Admin initialized with default credentials")
        
        _firebase_initialized = True
        
    except ValueError as e:
        # Already initialized
        if "already exists" in str(e):
            _firebase_initialized = True
            print("Firebase Admin already initialized")
        else:
            raise
    except Exception as e:
        print(f"Failed to initialize Firebase Admin: {e}")
        raise


# HTTP Bearer token security scheme
security = HTTPBearer(auto_error=False)


async def verify_firebase_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(security)
) -> dict:
    # LOCAL DEV BYPASS (do not enable in production)
    if os.getenv("BYPASS_AUTH", "").lower() == "true":
        return {"uid": os.getenv("DEV_UID", "local-dev-user"), "email": "local-dev@dartmouth.edu"}

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        decoded_token = auth.verify_id_token(credentials.credentials)
        return decoded_token

    except auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except auth.InvalidIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except auth.RevokedIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        print(f"Token verification error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed.",
            headers={"WWW-Authenticate": "Bearer"},
        )



async def get_current_user(token_data: dict = Depends(verify_firebase_token)) -> dict:
    """
    Extract current user information from verified token.
    
    Args:
        token_data: Decoded Firebase token
        
    Returns:
        dict: User information with standardized fields
    """

    # LOCAL DEV BYPASS (do not enable in prod) - by Rahul
    if os.getenv("BYPASS_AUTH", "").lower() == "true":
        return {"uid": os.getenv("DEV_UID", "local-dev-user"), "email": "local-dev@example.com"}

    return {
        'firebase_uid': token_data.get('uid'),
        'email': token_data.get('email'),
        'name': token_data.get('name'),
        'picture': token_data.get('picture'),
    }


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))
) -> Optional[dict]:
    """
    Get user information if token is provided, otherwise return None.
    Useful for endpoints that work for both authenticated and anonymous users.
    
    Args:
        credentials: Optional HTTP Bearer credentials
        
    Returns:
        dict or None: User information if authenticated, None otherwise
    """
    if credentials is None:
        return None
    
    try:
        decoded_token = auth.verify_id_token(credentials.credentials)
        return {
            'firebase_uid': decoded_token.get('uid'),
            'email': decoded_token.get('email'),
            'name': decoded_token.get('name'),
            'picture': decoded_token.get('picture'),
        }
    except Exception:
        return None


async def get_user_flexible(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
    api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> dict:
    """
    Accept either Firebase token OR API key for authentication.

    API key is checked first (simpler for external apps).
    Falls back to Firebase token if no API key provided.

    Returns:
        dict: User information with auth_method field

    Raises:
        HTTPException: 401 if neither auth method succeeds
    """
    # Try API key first (simpler for external apps)
    if api_key:
        valid_keys_str = os.getenv("DIALOGUES_API_KEYS", "")
        valid_keys = [k.strip() for k in valid_keys_str.split(",") if k.strip()]
        if valid_keys and api_key in valid_keys:
            return {"auth_method": "api_key", "firebase_uid": "api_key_user"}
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )

    # Fall back to Firebase token
    if credentials:
        token_data = await verify_firebase_token(credentials)
        return {
            'auth_method': 'firebase',
            'firebase_uid': token_data.get('uid'),
            'email': token_data.get('email'),
            'name': token_data.get('name'),
            'picture': token_data.get('picture'),
        }

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Provide X-API-Key header or Firebase Bearer token.",
    )
