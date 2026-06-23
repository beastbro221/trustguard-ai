# services/storage_service.py — Asset hosting via AWS S3 / Cloudflare R2.
#
# Handles file uploads (logos, branding assets) and returns public URLs.
# Falls back to local filesystem in development when AWS is not configured.

import io
import logging
import os
import uuid
from typing import Optional

from app.config import settings

logger = logging.getLogger("trustguard.storage")


def _get_s3_client():
    """Create an S3 client using boto3."""
    import boto3
    return boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    )


def upload_file(
    file_content: bytes,
    filename: str,
    content_type: str = "image/png",
    path_prefix: str = "branding",
) -> Optional[str]:
    """
    Upload a file to S3 and return the public URL.
    
    Args:
        file_content: Raw file bytes
        filename: Original filename (used for extension)
        content_type: MIME type
        path_prefix: S3 key prefix (e.g., 'branding', 'avatars')
    
    Returns:
        Public URL of the uploaded file, or None on failure.
    """
    ext = os.path.splitext(filename)[1] or ".png"
    key = f"{path_prefix}/{uuid.uuid4().hex}{ext}"

    if not settings.AWS_S3_BUCKET or not settings.AWS_ACCESS_KEY_ID:
        # Development fallback: save locally
        return _upload_local(file_content, key)

    try:
        client = _get_s3_client()
        client.put_object(
            Bucket=settings.AWS_S3_BUCKET,
            Key=key,
            Body=file_content,
            ContentType=content_type,
            ACL="public-read",
        )
        url = f"https://{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{key}"
        logger.info(f"Uploaded {key} to S3: {url}")
        return url
    except Exception as e:
        logger.error(f"S3 upload failed: {e}")
        return None


def delete_file(url: str) -> bool:
    """
    Delete a file from S3 by its URL.
    
    Args:
        url: The full S3 URL of the file to delete.
    
    Returns:
        True if deleted successfully.
    """
    if not settings.AWS_S3_BUCKET or not settings.AWS_ACCESS_KEY_ID:
        return True  # No-op in development

    try:
        # Extract key from URL
        key = url.split(f"{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/")[1]
        client = _get_s3_client()
        client.delete_object(Bucket=settings.AWS_S3_BUCKET, Key=key)
        logger.info(f"Deleted {key} from S3")
        return True
    except Exception as e:
        logger.error(f"S3 delete failed: {e}")
        return False


def _upload_local(file_content: bytes, key: str) -> str:
    """Development fallback: save to local uploads directory."""
    upload_dir = os.path.join(os.path.dirname(__file__), "..", "..", "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    filepath = os.path.join(upload_dir, key.replace("/", "_"))
    with open(filepath, "wb") as f:
        f.write(file_content)

    logger.info(f"[DEV] Saved file locally: {filepath}")
    return f"/uploads/{key.replace('/', '_')}"
