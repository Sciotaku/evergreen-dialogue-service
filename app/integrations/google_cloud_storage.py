"""
Google Cloud Storage Integration for Media Management
Handles uploading, deleting, and retrieving media files for dialogue pages
"""

import os
import uuid
from typing import Optional, Tuple
from google.cloud import storage
from google.oauth2 import service_account
import json


def get_storage_client() -> storage.Client:
    """
    Initialize and return a GCS client.
    
    Uses the same credentials pattern as Firebase:
    1. Try environment variables (FIREBASE_PRIVATE_KEY, etc.)
    2. Fall back to service account file path
    3. Fall back to application default credentials
    
    Returns:
        storage.Client: Authenticated GCS client
        
    Raises:
        Exception: If credentials cannot be found
    """
    # Try environment variables first (production)
    firebase_private_key = os.getenv('FIREBASE_PRIVATE_KEY')
    firebase_client_email = os.getenv('FIREBASE_CLIENT_EMAIL')
    firebase_project_id = os.getenv('GOOGLE_CLOUD_PROJECT')
    
    if firebase_private_key and firebase_client_email and firebase_project_id:
        # Use environment variables
        private_key = firebase_private_key.replace('\\n', '\n')
        
        service_account_info = {
            "type": "service_account",
            "project_id": firebase_project_id,
            "private_key": private_key,
            "client_email": firebase_client_email,
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        
        credentials = service_account.Credentials.from_service_account_info(
            service_account_info
        )
        return storage.Client(credentials=credentials, project=firebase_project_id)
    
    # Try service account file path (local development)
    service_account_path = os.getenv('FIREBASE_SERVICE_ACCOUNT_PATH')
    if service_account_path and os.path.exists(service_account_path):
        credentials = service_account.Credentials.from_service_account_file(
            service_account_path
        )
        # Read project ID from the file
        with open(service_account_path, 'r') as f:
            project_id = json.load(f).get('project_id')
        return storage.Client(credentials=credentials, project=project_id)
    
    # Fall back to application default credentials
    return storage.Client()


def get_bucket_name() -> str:
    """
    Get the GCS bucket name from environment variable.
    
    Returns:
        str: Bucket name
        
    Raises:
        ValueError: If GCS_MEDIA_BUCKET is not set
    """
    bucket_name = os.getenv('GCS_MEDIA_BUCKET')
    if not bucket_name:
        raise ValueError(
            "GCS_MEDIA_BUCKET environment variable is not set. "
            "Please set it to your Google Cloud Storage bucket name."
        )
    return bucket_name


def get_content_type(filename: str) -> str:
    """
    Determine content type from filename extension.
    
    Args:
        filename: Name of the file
        
    Returns:
        str: MIME type
    """
    extension = filename.lower().split('.')[-1] if '.' in filename else ''
    
    content_types = {
        # Images
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'png': 'image/png',
        'gif': 'image/gif',
        'webp': 'image/webp',
        'svg': 'image/svg+xml',
        
        # Videos
        'mp4': 'video/mp4',
        'webm': 'video/webm',
        'mov': 'video/quicktime',
        'avi': 'video/x-msvideo',
        
        # Audio
        'mp3': 'audio/mpeg',
        'wav': 'audio/wav',
        'ogg': 'audio/ogg',
    }
    
    return content_types.get(extension, 'application/octet-stream')


def get_media_type(content_type: str) -> str:
    """
    Determine media type category from content type.
    
    Args:
        content_type: MIME type
        
    Returns:
        str: 'image', 'video', 'audio', or 'other'
    """
    if content_type.startswith('image/'):
        return 'image'
    elif content_type.startswith('video/'):
        return 'video'
    elif content_type.startswith('audio/'):
        return 'audio'
    else:
        return 'other'


async def upload_media(
    file_data: bytes,
    filename: str,
    dialogue_id: str,
    page_id: str,
    content_type: Optional[str] = None
) -> Tuple[str, str]:
    """
    Upload media file to Google Cloud Storage.
    
    Files are organized by dialogue and page:
    dialogues/{dialogue_id}/{page_id}/{unique_filename}
    
    Args:
        file_data: Raw file bytes
        filename: Original filename (used for extension)
        dialogue_id: UUID of the dialogue
        page_id: ID of the page this media belongs to
        content_type: Optional MIME type (auto-detected if not provided)
        
    Returns:
        Tuple[str, str]: (public_url, media_type)
        
    Raises:
        Exception: If upload fails
    """
    try:
        # Get or detect content type
        if not content_type:
            content_type = get_content_type(filename)
        
        # Determine media type category
        media_type = get_media_type(content_type)
        
        # Generate unique filename to prevent collisions
        file_extension = filename.split('.')[-1] if '.' in filename else ''
        unique_filename = f"{uuid.uuid4()}.{file_extension}" if file_extension else str(uuid.uuid4())
        
        # Construct blob path: dialogues/{dialogue_id}/{page_id}/{filename}
        blob_path = f"dialogues/{dialogue_id}/{page_id}/{unique_filename}"
        
        # Upload to GCS
        client = get_storage_client()
        bucket_name = get_bucket_name()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_path)
        
        # Set metadata for proper CORS and caching
        blob.cache_control = "public, max-age=3600"
        blob.content_type = content_type
        
        # Upload with content type
        blob.upload_from_string(file_data, content_type=content_type)
        
        # Return public URL and media type
        public_url = blob.public_url
        
        return public_url, media_type
        
    except Exception as e:
        raise Exception(f"Failed to upload media to GCS: {str(e)}")


async def delete_media(media_url: str) -> bool:
    """
    Delete a media file from Google Cloud Storage.
    
    Args:
        media_url: Public URL of the media file
        
    Returns:
        bool: True if deleted successfully, False if file not found
        
    Raises:
        Exception: If deletion fails for reasons other than file not found
    """
    try:
        # Extract blob path from URL
        # URL format: https://storage.googleapis.com/{bucket}/{blob_path}
        bucket_name = get_bucket_name()
        
        if f"storage.googleapis.com/{bucket_name}/" not in media_url:
            raise ValueError(f"Invalid media URL format: {media_url}")
        
        # Extract blob path from URL
        blob_path = media_url.split(f"storage.googleapis.com/{bucket_name}/")[1]
        
        # Delete from GCS
        client = get_storage_client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_path)
        
        if blob.exists():
            blob.delete()
            return True
        else:
            return False
            
    except Exception as e:
        raise Exception(f"Failed to delete media from GCS: {str(e)}")


async def delete_page_media(dialogue_id: str, page_id: str) -> int:
    """
    Delete all media files associated with a specific page.
    
    Args:
        dialogue_id: UUID of the dialogue
        page_id: ID of the page
        
    Returns:
        int: Number of files deleted
        
    Raises:
        Exception: If deletion fails
    """
    try:
        client = get_storage_client()
        bucket_name = get_bucket_name()
        bucket = client.bucket(bucket_name)
        
        # List all blobs with the prefix
        prefix = f"dialogues/{dialogue_id}/{page_id}/"
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        # Delete each blob
        count = 0
        for blob in blobs:
            blob.delete()
            count += 1
        
        return count
        
    except Exception as e:
        raise Exception(f"Failed to delete page media from GCS: {str(e)}")


async def delete_dialogue_media(dialogue_id: str) -> int:
    """
    Delete all media files associated with a dialogue.

    Args:
        dialogue_id: UUID of the dialogue

    Returns:
        int: Number of files deleted

    Raises:
        Exception: If deletion fails
    """
    try:
        client = get_storage_client()
        bucket_name = get_bucket_name()
        bucket = client.bucket(bucket_name)

        # List all blobs with the prefix
        prefix = f"dialogues/{dialogue_id}/"
        blobs = list(bucket.list_blobs(prefix=prefix))

        # Delete each blob
        count = 0
        for blob in blobs:
            blob.delete()
            count += 1

        return count

    except Exception as e:
        raise Exception(f"Failed to delete dialogue media from GCS: {str(e)}")


# =============================================================================
# Media Library Functions
# =============================================================================

async def upload_library_media(
    file_data: bytes,
    filename: str,
    content_type: Optional[str] = None
) -> Tuple[str, str, str, str]:
    """
    Upload media file to the centralized media library.

    Files are stored directly at: library/{unique_filename}

    Args:
        file_data: Raw file bytes
        filename: Original filename from user
        content_type: Optional MIME type (auto-detected if not provided)

    Returns:
        Tuple[str, str, str, str]: (public_url, media_type, stored_filename, unique_id)

    Raises:
        Exception: If upload fails
    """
    try:
        # Get or detect content type
        if not content_type:
            content_type = get_content_type(filename)

        # Determine media type category
        media_type = get_media_type(content_type)

        # Clean filename but preserve original for display
        # Remove any path components and keep just the filename
        safe_filename = filename.split('/')[-1].split('\\')[-1]
        
        # Split filename into name and extension
        if '.' in safe_filename:
            name_part, ext = safe_filename.rsplit('.', 1)
            # Create unique filename: originalname_uuid.ext
            unique_id = str(uuid.uuid4())
            stored_filename = f"{name_part}_{unique_id}.{ext}"
        else:
            # No extension, just append UUID
            unique_id = str(uuid.uuid4())
            stored_filename = f"{safe_filename}_{unique_id}"

        # Construct blob path: library/{unique_filename}
        blob_path = f"library/{stored_filename}"

        # Upload to GCS
        client = get_storage_client()
        bucket_name = get_bucket_name()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_path)

        # Set metadata for proper CORS and caching
        blob.cache_control = "public, max-age=3600"
        blob.content_type = content_type

        # Upload with content type
        blob.upload_from_string(file_data, content_type=content_type)

        # Return public URL, media type, stored filename, and unique id
        # Construct proper public URL format
        public_url = f"https://storage.googleapis.com/{bucket_name}/{blob_path}"

        return public_url, media_type, stored_filename, unique_id

    except Exception as e:
        raise Exception(f"Failed to upload media to library: {str(e)}")


async def delete_library_media(media_url: str) -> bool:
    """
    Delete a media file from the library.

    Args:
        media_url: Public URL of the media file

    Returns:
        bool: True if deleted successfully, False if file not found

    Raises:
        Exception: If deletion fails for reasons other than file not found
    """
    try:
        # Extract blob path from URL
        bucket_name = get_bucket_name()

        if f"storage.googleapis.com/{bucket_name}/" not in media_url:
            raise ValueError(f"Invalid media URL format: {media_url}")

        # Extract blob path from URL using safer method
        parts = media_url.split(f"storage.googleapis.com/{bucket_name}/")
        if len(parts) != 2 or not parts[1]:
            raise ValueError(f"Invalid media URL format: unable to extract blob path from {media_url}")
        
        blob_path = parts[1]

        # Verify this is a library path
        if not blob_path.startswith("library/"):
            raise ValueError(f"URL is not a library media URL: {media_url}")

        # Delete from GCS
        client = get_storage_client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_path)

        if blob.exists():
            blob.delete()
            return True
        else:
            return False

    except Exception as e:
        raise Exception(f"Failed to delete library media from GCS: {str(e)}")
