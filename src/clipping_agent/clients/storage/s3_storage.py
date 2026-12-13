from pathlib import Path
from typing import BinaryIO

import boto3
from botocore.exceptions import ClientError

from clipping_agent.clients.storage.base import Storage, StorageFolder


class S3Storage(Storage):
    """Stores files in an AWS S3 bucket, as objects keyed "<folder>/<uuid><ext>"."""

    def __init__(self, bucket: str, region: str | None = None, profile: str | None = None) -> None:
        self._bucket = bucket
        session = boto3.Session(profile_name=profile, region_name=region)
        self._client = session.client("s3")

    def save(self, folder: StorageFolder, data: BinaryIO, content_type: str | None = None) -> str:
        key = self._new_key(folder, content_type)
        self._client.upload_fileobj(
            data,
            self._bucket,
            key,
            ExtraArgs={"ContentType": content_type or "application/octet-stream"},
        )
        return key

    def get(self, key: str) -> BinaryIO:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                raise FileNotFoundError(f"No such file in storage: {key}") from e
            raise
        return response["Body"]

    def download(self, key: str, dest: Path) -> None:
        """Streams the object to disk in parallel chunks (never fully in memory)."""
        try:
            self._client.download_file(self._bucket, key, str(dest))
        except ClientError as e:
            if e.response["Error"]["Code"] in {"404", "NoSuchKey"}:
                raise FileNotFoundError(f"No such file in storage: {key}") from e
            raise

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def get_url(self, key: str, expires_in: int) -> str:
        """A presigned URL: anyone holding it can GET this one object until it expires."""
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_in,
        )
