import os
import uuid
import hashlib
from fastapi import UploadFile
from app.core.config import settings

class StorageService:
    def __init__(self):
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    async def save_upload_file(self, upload_file: UploadFile) -> tuple[str, str, int, str]:
        """
        Saves uploaded file to disk with a UUID prefix.
        Returns (stored_path, original_filename, file_size, sha256_hash).
        """
        ext = os.path.splitext(upload_file.filename or "")[1].lower()
        if not ext and upload_file.content_type:
            mime_map = {
                "application/pdf": ".pdf",
                "image/png": ".png",
                "image/jpeg": ".jpg",
                "image/jpg": ".jpg",
                "image/webp": ".webp",
            }
            ext = mime_map.get(upload_file.content_type.lower(), "")

        unique_filename = f"{uuid.uuid4()}{ext}"
        target_path = os.path.join(settings.UPLOAD_DIR, unique_filename)

        sha256 = hashlib.sha256()
        file_size = 0

        with open(target_path, "wb") as out_file:
            while chunk := await upload_file.read(1024 * 64):
                file_size += len(chunk)
                sha256.update(chunk)
                out_file.write(chunk)

        # Reset cursor position
        await upload_file.seek(0)
        return target_path, upload_file.filename or "invoice", file_size, sha256.hexdigest()

storage_service = StorageService()
