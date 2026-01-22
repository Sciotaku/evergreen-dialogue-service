from fastapi import APIRouter
from datetime import datetime, timezone
from typing import Any, Dict

router = APIRouter(prefix="/health", tags=["Health"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check_database() -> Dict[str, Any]:
    """Check database connectivity."""
    try:
        from sqlalchemy import text
        from app.functions.database import engine

        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))

        return {"status": "OK"}
    except Exception as e:
        return {
            "status": "FAIL",
            "error": str(e),
        }


def _check_firebase() -> Dict[str, Any]:
    """Check Firebase admin app initialization."""
    try:
        import firebase_admin
        # get_app() will raise if not initialized
        firebase_admin.get_app()
        return {"status": "OK"}
    except ImportError as e:
        # firebase_admin not available
        return {
            "status": "FAIL",
            "error": f"Firebase admin SDK import failed: {str(e)}",
        }
    except Exception as e:
        # Firebase not initialized or other Firebase error
        return {
            "status": "FAIL",
            "error": str(e),
        }


def _check_gcs() -> Dict[str, Any]:
    """Check Google Cloud Storage bucket existence."""
    try:
        from app.integrations.google_cloud_storage import get_storage_client, get_bucket_name

        client = get_storage_client()
        bucket_name = get_bucket_name()
        bucket = client.bucket(bucket_name)
        exists = bucket.exists()

        if exists:
            return {"status": "OK", "bucket": bucket_name}
        else:
            return {
                "status": "FAIL",
                "bucket": bucket_name,
                "error": "bucket does not exist or is inaccessible",
            }
    except ImportError as e:
        # integration module not present
        return {
            "status": "FAIL",
            "error": f"GCS integration import failed: {str(e)}",
        }
    except Exception as e:
        return {
            "status": "FAIL",
            "error": str(e),
        }


def _check_openai() -> Dict[str, Any]:
    """Check OpenAI API key presence and client creation."""
    try:
        from app.integrations.openai import get_openai_client
        import os

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return {"status": "FAIL", "error": "OPENAI_API_KEY not set"}

        # Only attempt to construct client; avoid a live API call here
        get_openai_client()
        return {"status": "OK"}
    except ImportError as e:
        return {
            "status": "FAIL",
            "error": f"OpenAI integration import failed: {str(e)}",
        }
    except Exception as e:
        return {
            "status": "FAIL",
            "error": str(e),
        }


@router.get("")
async def health_check() -> Dict[str, Any]:
    """
    Comprehensive health endpoint.

    Returns the overall status plus per-component checks for:
    - database (SQLAlchemy engine)
    - firebase (admin SDK initialization)
    - gcs (Google Cloud Storage bucket existence)
    - openai (presence of API key / client creation)

    This endpoint is conservative: it will attempt lightweight checks and
    include any error messages encountered. It never raises; instead, it
    reports component-level failures and sets overall status to "FAIL" when
    any component is unhealthy.
    """

    results: Dict[str, Any] = {
        "checked_at": _now_iso(),
        "components": {},
    }

    # Run all component checks
    results["components"]["database"] = _check_database()
    results["components"]["firebase"] = _check_firebase()
    results["components"]["gcs"] = _check_gcs()
    results["components"]["openai"] = _check_openai()

    # Determine overall status based on component results
    overall_status = "OK"
    for component_result in results["components"].values():
        if component_result.get("status") == "FAIL":
            overall_status = "FAIL"
            break

    results["status"] = overall_status
    return results
