import io
import re
import warnings
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.ml.predict import PredictionError, predict
from app.models import Scan, User
from app.schemas import ScanHistoryOutput, ScanOutput
from app.security import enforce_auth_rate_limit, require_csrf


router = APIRouter(prefix="/api/scans", tags=["scans"])
settings = get_settings()
ALLOWED_CROPS = {"Tomato", "Potato", "Maize"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
FORMAT_TO_EXTENSION = {"JPEG": {".jpg", ".jpeg"}, "PNG": {".png"}, "WEBP": {".webp"}}
CHUNK_SIZE = 64 * 1024
MAX_IMAGE_PIXELS = 25_000_000


def as_scan_output(scan: Scan) -> ScanOutput:
    output = ScanOutput.model_validate(scan)
    return output.model_copy(update={"image_url": f"/api/scans/{scan.id}/image"})


async def analyze_scan(scan: Scan, image_path: Path, db: Session) -> Scan:
    scan.status = "analyzing"
    db.commit()
    try:
        result = await run_in_threadpool(predict, image_path, scan.crop)
        scan.predicted_label = result["predicted_label"]
        scan.confidence = result["confidence"]
        scan.recommendation = result["recommendation"]
        scan.recommendation_actions = result["recommendation_actions"]
        scan.prediction_mode = result["prediction_mode"]
        scan.is_confident = result.get("is_confident", False)
        scan.explanation = result["explanation"]
        scan.status = "analyzed"
    except PredictionError as exc:
        scan.status = "analysis_failed"
        scan.explanation = str(exc)
        scan.predicted_label = None
        scan.confidence = None
        scan.recommendation = None
        scan.recommendation_actions = None
        scan.is_confident = None
    db.commit()
    db.refresh(scan)
    return scan


def safe_display_filename(filename: str | None) -> str:
    # Treat both Windows and POSIX separators as path separators. The supplied
    # name is display-only; stored files always get a generated UUID name.
    leaf = (filename or "leaf-image").replace("\\", "/").split("/")[-1]
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", leaf).strip(" .")
    return (cleaned or "leaf-image")[:160]


async def read_limited(file: UploadFile, limit: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Image is larger than the 5 MB upload limit.",
            )
        chunks.append(chunk)
    if total == 0:
        raise HTTPException(status_code=400, detail="Choose an image before uploading.")
    return b"".join(chunks)


def sanitize_image(raw: bytes, original_filename: str) -> bytes:
    extension = Path(original_filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Use a JPG, PNG, or WebP image.")

    try:
        Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                actual_format = image.format
                if actual_format not in FORMAT_TO_EXTENSION:
                    raise HTTPException(status_code=415, detail="The uploaded file is not a supported image.")
                if extension not in FORMAT_TO_EXTENSION[actual_format]:
                    raise HTTPException(status_code=415, detail="The file extension does not match its image content.")
                if getattr(image, "n_frames", 1) != 1:
                    raise HTTPException(status_code=415, detail="Animated images are not supported. Upload a still photo.")
                image.verify()

            with Image.open(io.BytesIO(raw)) as image:
                image = ImageOps.exif_transpose(image)
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise HTTPException(status_code=413, detail="Image dimensions are too large to process safely.")
                clean_image = image.convert("RGB")
                output = io.BytesIO()
                # Re-encoding to a fresh JPEG removes EXIF and other embedded
                # metadata while making the downstream model input consistent.
                clean_image.save(output, format="JPEG", quality=90, optimize=True)
                return output.getvalue()
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(status_code=413, detail="Image dimensions are too large to process safely.")
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=415, detail="The uploaded file could not be decoded as an image.")


@router.post("", response_model=ScanOutput, status_code=status.HTTP_201_CREATED)
async def upload_scan(
    request: Request,
    response: Response,
    crop: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Scan:
    require_csrf(request)
    enforce_auth_rate_limit(request, "upload")
    if crop not in ALLOWED_CROPS:
        raise HTTPException(status_code=422, detail="Choose Tomato, Potato, or Maize.")

    try:
        display_name = safe_display_filename(file.filename)
        raw = await read_limited(file, settings.max_upload_bytes)
        clean_bytes = sanitize_image(raw, display_name)
        stored_filename = f"{uuid4().hex}.jpg"
        upload_dir = settings.upload_path
        upload_dir.mkdir(parents=True, exist_ok=True)
        output_path = (upload_dir / stored_filename).resolve()
        if output_path.parent != upload_dir:
            raise HTTPException(status_code=500, detail="Could not safely store the image.")

        try:
            with output_path.open("xb") as saved_file:
                saved_file.write(clean_bytes)
            scan = Scan(
                user_id=user.id,
                crop=crop,
                original_filename=display_name,
                stored_filename=stored_filename,
                content_type="image/jpeg",
                file_size=len(clean_bytes),
                status="uploaded",
            )
            db.add(scan)
            db.commit()
            db.refresh(scan)
        except Exception:
            db.rollback()
            output_path.unlink(missing_ok=True)
            raise
    finally:
        await file.close()

    scan = await analyze_scan(scan, output_path, db)
    response.headers["Cache-Control"] = "no-store"
    return as_scan_output(scan)


@router.get("", response_model=ScanHistoryOutput)
def list_scans(
    limit: int = 12,
    offset: int = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    limit = min(max(limit, 1), 50)
    offset = max(offset, 0)
    base_query = db.query(Scan).filter(Scan.user_id == user.id)
    total = base_query.with_entities(func.count(Scan.id)).scalar() or 0
    scans = (
        base_query.order_by(Scan.created_at.desc(), Scan.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "scans": [as_scan_output(scan) for scan in scans],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/{scan_id}/analyze", response_model=ScanOutput)
async def retry_analysis(
    scan_id: int,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ScanOutput:
    require_csrf(request)
    scan = db.query(Scan).filter(Scan.id == scan_id, Scan.user_id == user.id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found.")
    image_path = (settings.upload_path / scan.stored_filename).resolve()
    if image_path.parent != settings.upload_path or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Stored image not found.")
    scan = await analyze_scan(scan, image_path, db)
    response.headers["Cache-Control"] = "no-store"
    return as_scan_output(scan)


@router.get("/{scan_id}/image")
def get_scan_image(
    scan_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FileResponse:
    scan = db.query(Scan).filter(Scan.id == scan_id, Scan.user_id == user.id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Image not found.")
    image_path = (settings.upload_path / scan.stored_filename).resolve()
    if image_path.parent != settings.upload_path or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")
    return FileResponse(
        image_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scan(
    scan_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    require_csrf(request)
    scan = db.query(Scan).filter(Scan.id == scan_id, Scan.user_id == user.id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found.")
    image_path = (settings.upload_path / scan.stored_filename).resolve()
    if image_path.parent != settings.upload_path:
        raise HTTPException(status_code=500, detail="Could not safely delete the image.")
    db.delete(scan)
    db.commit()
    image_path.unlink(missing_ok=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
