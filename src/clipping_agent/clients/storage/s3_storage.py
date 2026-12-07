import mimetypes
from typing import BinaryIO

import boto3
from botocore.exceptions import ClientError

from clipping_agent.clients.storage.base import Storage, StorageFolder


class S3Storage(Storage):
    """Stores files in an AWS S3 bucket, as objects named "<folder>/<file_name>"."""

    def __init__(self, bucket: str, region: str | None = None) -> None:
        self._bucket = bucket
        self._client = boto3.client("s3", region_name=region)

    @staticmethod
    def _key(path: StorageFolder, file_name: str) -> str:
        """S3 has no real folders: "videos/abc.mp4" is just the object's name (its key)."""
        if "/" in file_name or file_name in {"", ".", ".."}:
            raise ValueError(f"Invalid file name: {file_name!r}")
        return f"{path}/{file_name}"

    def save(self, path: StorageFolder, file_name: str, data: BinaryIO) -> str:
        key = self._key(path, file_name)
        content_type = mimetypes.guess_type(file_name)[0] or "application/octet-stream"

        self._client.upload_fileobj(
            data, self._bucket, key, ExtraArgs={"ContentType": content_type}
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

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def get_url(self, key: str, expires_in: int) -> str:
        """A presigned URL: anyone holding it can GET this one object until it expires."""
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_in,
        )
