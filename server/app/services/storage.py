import os
import uuid
import logging
from pathlib import Path
from typing import Optional

import boto3
from botocore.exceptions import ClientError

from app.config import get_settings

logger = logging.getLogger(__name__)


class StorageService:
    def __init__(self):
        self.settings = get_settings()
        self._client = None
        self.local_base = Path("./uploads")

    def _get_client(self):
        if self._client is None:
            kwargs = {
                "region_name": self.settings.s3_region,
                "aws_access_key_id": self.settings.s3_access_key,
                "aws_secret_access_key": self.settings.s3_secret_key,
            }
            if self.settings.s3_endpoint_url:
                kwargs["endpoint_url"] = self.settings.s3_endpoint_url
            self._client = boto3.client("s3", **kwargs)
        return self._client

    def _ensure_bucket(self):
        client = self._get_client()
        try:
            client.head_bucket(Bucket=self.settings.s3_bucket)
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code in ("404", "NoSuchBucket"):
                try:
                    if self.settings.s3_region == "us-east-1":
                        client.create_bucket(Bucket=self.settings.s3_bucket)
                    else:
                        client.create_bucket(
                            Bucket=self.settings.s3_bucket,
                            CreateBucketConfiguration={"LocationConstraint": self.settings.s3_region},
                        )
                    # Make bucket public-read for local dev
                    if self.settings.s3_endpoint_url:
                        client.put_bucket_policy(
                            Bucket=self.settings.s3_bucket,
                            Policy='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":"*","Action":"s3:GetObject","Resource":"arn:aws:s3:::' + self.settings.s3_bucket + '/*"}]}',
                        )
                    logger.info(f"Created bucket: {self.settings.s3_bucket}")
                except ClientError as create_err:
                    logger.warning(f"Could not create bucket: {create_err}")

    def upload_file_sync(
        self, file_content: bytes, filename: str, content_type: str = "image/jpeg"
    ) -> str:
        if self.settings.use_local_storage:
            return self._upload_local(file_content, filename)

        self._ensure_bucket()
        key = f"images/{filename}"
        client = self._get_client()
        try:
            client.put_object(
                Bucket=self.settings.s3_bucket,
                Key=key,
                Body=file_content,
                ContentType=content_type,
            )
            if self.settings.s3_endpoint_url:
                return f"{self.settings.s3_endpoint_url}/{self.settings.s3_bucket}/{key}"
            return f"https://{self.settings.s3_bucket}.s3.{self.settings.s3_region}.amazonaws.com/{key}"
        except ClientError as e:
            logger.error(f"S3 upload error: {e}")
            # Fallback to local storage
            return self._upload_local(file_content, filename)

    def _upload_local(self, file_content: bytes, filename: str) -> str:
        self.local_base.mkdir(parents=True, exist_ok=True)
        filepath = self.local_base / filename
        filepath.write_bytes(file_content)
        return f"/uploads/{filename}"

    def get_file_bytes(self, url: str) -> Optional[bytes]:
        """Download file bytes from a URL or local path."""
        if url.startswith("/uploads/"):
            # Local storage
            filepath = Path(".") / url.lstrip("/")
            if filepath.exists():
                return filepath.read_bytes()
            return None

        # S3/MinIO
        try:
            import requests
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                return resp.content
        except Exception as e:
            logger.error(f"Failed to download file from {url}: {e}")

        return None

    def generate_unique_filename(self, original_name: str = "image.jpg") -> str:
        ext = Path(original_name).suffix or ".jpg"
        return f"{uuid.uuid4().hex}{ext}"


def get_storage() -> StorageService:
    return StorageService()
