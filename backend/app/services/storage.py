import hashlib
import logging
import os
import shutil
import tempfile
import time
import uuid
from typing import Any, Dict, Optional

import cloudinary
import cloudinary.uploader
import cloudinary.utils
import httpx
from fastapi import UploadFile

from app.core.config import settings

logger = logging.getLogger("hisab.storage")

MIME_EXT_MAP = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
}


class StorageConfigurationError(RuntimeError):
    """Raised when persistent storage is required (e.g. production) but not configured."""


class StorageUnavailableError(RuntimeError):
    """Raised when a remote storage operation fails temporarily."""


class StorageService:
    """
    Handles invoice file persistence with Cloudinary in production (or whenever configured),
    and local filesystem fallback strictly for local development and automated tests.
    """

    @staticmethod
    def _resolve_extension(filename: Optional[str], mime_type: Optional[str]) -> str:
        ext = os.path.splitext(filename or "")[1].lower()
        if not ext and mime_type:
            ext = MIME_EXT_MAP.get(mime_type.lower(), "")
        return ext

    @staticmethod
    def _configure_cloudinary() -> None:
        if settings.is_production and not settings.is_cloudinary_configured:
            raise StorageConfigurationError(
                "Cloudinary storage is required in production. Please configure "
                "CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
            )
        if settings.is_cloudinary_configured:
            cloudinary.config(
                cloud_name=settings.CLOUDINARY_CLOUD_NAME.strip(),
                api_key=settings.CLOUDINARY_API_KEY.strip(),
                api_secret=settings.CLOUDINARY_API_SECRET.strip(),
                secure=True,
            )

    async def read_to_temp(self, upload_file: UploadFile) -> tuple[str, str, int, str]:
        """
        Streams an UploadFile into a temporary file on disk for validation and OCR.
        Returns (temp_path, original_filename, file_size, sha256_hash).
        Caller is responsible for removing temp_path.
        """
        ext = self._resolve_extension(upload_file.filename, upload_file.content_type)
        fd, temp_path = tempfile.mkstemp(prefix="hisab_upload_", suffix=ext)
        sha256 = hashlib.sha256()
        file_size = 0

        try:
            with os.fdopen(fd, "wb") as out_file:
                while chunk := await upload_file.read(1024 * 64):
                    file_size += len(chunk)
                    sha256.update(chunk)
                    out_file.write(chunk)
        except Exception:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise

        await upload_file.seek(0)
        return temp_path, upload_file.filename or "invoice", file_size, sha256.hexdigest()

    def store_file(
        self,
        temp_path: str,
        original_filename: str,
        mime_type: Optional[str],
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Persists the validated document file to Cloudinary when configured,
        or to local UPLOAD_DIR only in non-production environments when Cloudinary
        credentials are absent.
        """
        self._configure_cloudinary()
        ext = self._resolve_extension(original_filename, mime_type)
        is_pdf = (mime_type or "").lower() == "application/pdf" or ext == ".pdf"

        if settings.is_cloudinary_configured:
            resource_type = "raw" if is_pdf else "image"
            asset_uuid = str(uuid.uuid4())
            public_id = f"{asset_uuid}.pdf" if is_pdf else asset_uuid
            folder = f"hisaab/invoices/{user_id}"

            try:
                upload_result = cloudinary.uploader.upload(
                    temp_path,
                    folder=folder,
                    public_id=public_id,
                    resource_type=resource_type,
                    use_filename=False,
                    unique_filename=False,
                    overwrite=False,
                )
            except Exception as exc:
                logger.error("Cloudinary upload failed: %s", exc, exc_info=True)
                raise StorageUnavailableError("Failed to upload document to Cloudinary storage.") from exc

            return {
                "storage_provider": "cloudinary",
                "stored_path": None,
                "cloudinary_public_id": upload_result.get("public_id"),
                "cloudinary_secure_url": upload_result.get("secure_url"),
                "cloudinary_resource_type": upload_result.get("resource_type", resource_type),
            }

        # Local development / automated test fallback (never reached in production)
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        unique_filename = f"{uuid.uuid4()}{ext}"
        target_path = os.path.join(settings.UPLOAD_DIR, unique_filename)
        shutil.copyfile(temp_path, target_path)
        return {
            "storage_provider": "local",
            "stored_path": target_path,
            "cloudinary_public_id": None,
            "cloudinary_secure_url": None,
            "cloudinary_resource_type": None,
        }

    def fetch_file_bytes(self, invoice: Any) -> bytes:
        """
        Retrieves the exact original document bytes from Cloudinary or local fallback.
        Raises FileNotFoundError if the document does not exist or has no file reference.
        """
        has_cloudinary_ref = bool(
            getattr(invoice, "cloudinary_secure_url", None)
            or getattr(invoice, "cloudinary_public_id", None)
        )

        if has_cloudinary_ref:
            self._configure_cloudinary()
            url = getattr(invoice, "cloudinary_secure_url", None)
            if not url and getattr(invoice, "cloudinary_public_id", None):
                url, _ = cloudinary.utils.cloudinary_url(
                    invoice.cloudinary_public_id,
                    resource_type=getattr(invoice, "cloudinary_resource_type", None) or "image",
                    secure=True,
                )
            if not url:
                raise FileNotFoundError("Original document reference is missing.")

            try:
                resp = httpx.get(url, timeout=30.0, follow_redirects=True)
            except httpx.HTTPError as exc:
                logger.error("Failed to fetch Cloudinary asset %s: %s", url, exc)
                raise StorageUnavailableError("Unable to retrieve document from file storage.") from exc

            if resp.status_code == 404:
                raise FileNotFoundError("Original document file was not found in storage.")
            if resp.status_code >= 400:
                raise StorageUnavailableError(
                    f"Storage returned HTTP {resp.status_code} while retrieving document."
                )
            return resp.content

        stored_path = getattr(invoice, "stored_path", None)
        if stored_path and os.path.exists(stored_path):
            with open(stored_path, "rb") as f:
                return f.read()

        raise FileNotFoundError("Original document file is missing or unavailable.")

    def download_to_temp(self, invoice: Any) -> str:
        """Downloads the original invoice document to a temporary path for OCR reprocessing."""
        file_bytes = self.fetch_file_bytes(invoice)
        ext = self._resolve_extension(
            getattr(invoice, "original_filename", None),
            getattr(invoice, "mime_type", None),
        )
        fd, temp_path = tempfile.mkstemp(prefix="hisab_reprocess_", suffix=ext)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(file_bytes)
        except Exception:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise
        return temp_path

    def delete_asset(
        self,
        *,
        cloudinary_public_id: Optional[str] = None,
        cloudinary_resource_type: Optional[str] = None,
        stored_path: Optional[str] = None,
        max_retries: int = 3,
    ) -> None:
        """
        Deletes an invoice's stored file from Cloudinary (with bounded retry) and/or local disk.
        Treats already-missing Cloudinary assets ('not found') as cleanly deleted.
        Raises StorageUnavailableError if Cloudinary deletion fails after retries.
        """
        if cloudinary_public_id:
            if not settings.is_cloudinary_configured:
                raise StorageUnavailableError(
                    "Cloudinary credentials are not configured to delete the stored file."
                )
            self._configure_cloudinary()
            resource_type = cloudinary_resource_type or "image"
            last_exc: Optional[Exception] = None

            for attempt in range(max_retries):
                try:
                    res = cloudinary.uploader.destroy(
                        cloudinary_public_id,
                        resource_type=resource_type,
                        invalidate=True,
                    )
                    result_status = (res or {}).get("result")
                    if result_status in ("ok", "not found"):
                        last_exc = None
                        break
                    last_exc = StorageUnavailableError(
                        f"Unexpected Cloudinary delete response: {res}"
                    )
                except Exception as exc:
                    last_exc = exc

                if attempt < max_retries - 1:
                    time.sleep(0.25 * (attempt + 1))

            if last_exc is not None:
                logger.error(
                    "Failed to delete Cloudinary asset %s after %d attempts: %s",
                    cloudinary_public_id,
                    max_retries,
                    last_exc,
                )
                raise StorageUnavailableError(
                    "Temporary storage error while deleting the document asset. Please retry."
                ) from last_exc

        if stored_path and os.path.exists(stored_path):
            try:
                os.remove(stored_path)
            except OSError as exc:
                logger.warning("Failed to delete local file %s: %s", stored_path, exc)


storage_service = StorageService()
