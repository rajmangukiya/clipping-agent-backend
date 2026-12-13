from pathlib import Path
from typing import BinaryIO

import boto3
from boto3.exceptions import Boto3Error
from botocore.exceptions import BotoCoreError, ClientError

from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.clients.storage.exceptions import StorageError, StorageFileNotFound

_BOTO_ERRORS = (ClientError, BotoCoreError, Boto3Error)
_MISSING_CODES = {"404", "NoSuchKey", "NotFound"}


def _reason(error: Exception) -> str:
    """A short, safe description of a boto error, e.g. "AccessDenied: Access Denied"."""
    if isinstance(error, ClientError):
        info = error.response.get("Error", {})
        code, message = info.get("Code", "Unknown"), info.get("Message", "")
        return f"{code}: {message}" if message else code
    return str(error)


def _is_missing(error: Exception) -> bool:
    return isinstance(error, ClientError) and error.response.get("Error", {}).get("Code") in _MISSING_CODES


class S3Storage(Storage):
    """Stores files in an AWS S3 bucket, as objects keyed "<folder>/<uuid><ext>"."""

    def __init__(self, bucket: str, region: str | None = None, profile: str | None = None) -> None:
        self._bucket = bucket
        # profile=None -> boto3's normal lookup (env vars, [default] profile, IAM role)
        session = boto3.Session(profile_name=profile, region_name=region)
        self._client = session.client("s3")

    def save(self, folder: StorageFolder, data: BinaryIO, content_type: str | None = None) -> str:
        key = self._new_key(folder, content_type)
        try:
            self._client.upload_fileobj(
                data,
                self._bucket,
                key,
                ExtraArgs={"ContentType": content_type or "application/octet-stream"},
            )
        except _BOTO_ERRORS as e:
            raise StorageError("upload", key, _reason(e)) from e
        return key

    def get(self, key: str) -> BinaryIO:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
        except _BOTO_ERRORS as e:
            if _is_missing(e):
                raise StorageFileNotFound("read", key) from e
            raise StorageError("read", key, _reason(e)) from e
        return response["Body"]

    def download(self, key: str, dest: Path) -> None:
        """Streams the object to disk in parallel chunks (never fully in memory)."""
        try:
            self._client.download_file(self._bucket, key, str(dest))
        except _BOTO_ERRORS as e:
            if _is_missing(e):
                raise StorageFileNotFound("download", key) from e
            raise StorageError("download", key, _reason(e)) from e

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except _BOTO_ERRORS as e:
            raise StorageError("delete", key, _reason(e)) from e

    def get_url(self, key: str, expires_in: int) -> str:
        """A presigned URL: anyone holding it can GET this one object until it expires."""
        try:
            return self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expires_in,
            )
        except _BOTO_ERRORS as e:
            raise StorageError("presign url", key, _reason(e)) from e
