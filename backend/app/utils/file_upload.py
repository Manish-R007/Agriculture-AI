"""
AgriConnect AI - Secure File Upload Utility
Validates file size, MIME type, and actual image integrity via Pillow.
"""

import os
import uuid
from io import BytesIO
from fastapi import UploadFile, HTTPException, status
from PIL import Image
from app.core.config import settings


async def save_uploaded_image(file: UploadFile, subfolder: str) -> str:
    """Validate and save an uploaded image under uploads/<subfolder>/ and return its URL path."""
    if file.content_type not in settings.allowed_image_types_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image type '{file.content_type}'. Allowed: JPEG, PNG, WebP.",
        )

    contents = await file.read()
    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(contents) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum size of {settings.MAX_FILE_SIZE_MB} MB.",
        )

    # Verify image integrity using Pillow
    try:
        img = Image.open(BytesIO(contents))
        img.verify()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        )

    ext_map = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }
    ext = ext_map.get(file.content_type, ".jpg")
    filename = f"{uuid.uuid4().hex}{ext}"

    target_dir = os.path.join(settings.UPLOAD_DIR, subfolder)
    os.makedirs(target_dir, exist_ok=True)
    target_path = os.path.join(target_dir, filename)

    with open(target_path, "wb") as f:
        f.write(contents)

    return f"/uploads/{subfolder}/{filename}"
