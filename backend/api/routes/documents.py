"""documents API — Upload, list, delete documents."""

import asyncio,os,json
from fastapi import APIRouter, UploadFile, File, BackgroundTasks, Form, HTTPException, status, Depends
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.responses import StreamingResponse
import docx
from pypdf import PdfReader
import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import ArqRedis, RedisSettings


from backend.db.base import get_db, AsyncSessionLocal
from backend.api.deps import get_current_user,require_document_quota
from backend.core.config import settings
from backend.core.indexer import Indexer
from backend.core.retriever import Retriever
from backend.models.schemas import (
    DocumentUploadResponse,
    DocumentListResponse,
    DocumentDeleteResponse,
    IndexJobStatusResponse,
    DocumentItem
)
from backend.models import models
from backend.services.session_service import SessionService
from backend.services.quota_service import validate_document_pages, ROLE_DOCUMENT_LIMITS

import logging

logger = logging.getLogger(__name__)

router = APIRouter()

# Redis + ARQ job queue configuration (with local in-memory fallback if Redis is unreachable)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
_JOB_KEY_PREFIX = "knowvex:index_job:"
_JOB_TTL_SECONDS = 86400
_INDEX_JOBS: dict[str, dict] = {}
_redis_client: aioredis.Redis | None = None
_arq_pool: ArqRedis | None = None


def _get_redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(REDIS_URL)


def _get_redis_client() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis_client


async def _get_arq_pool() -> ArqRedis:
    global _arq_pool
    if _arq_pool is None:
        _arq_pool = await create_pool(_get_redis_settings())
    return _arq_pool


async def _set_job_state(job_id: str, payload: dict) -> None:
    _INDEX_JOBS[job_id] = payload
    try:
        client = _get_redis_client()
        await client.set(f"{_JOB_KEY_PREFIX}{job_id}", json.dumps(payload), ex=_JOB_TTL_SECONDS)
    except Exception as exc:
        logger.warning("[documents:redis_state_write_failed] job_id=%s error=%s", job_id, exc)


async def _get_job_state(job_id: str) -> dict | None:
    try:
        client = _get_redis_client()
        raw = await client.get(f"{_JOB_KEY_PREFIX}{job_id}")
        if raw:
            return json.loads(raw)
    except Exception as exc:
        logger.warning("[documents:redis_state_read_failed] job_id=%s error=%s", job_id, exc)
    return _INDEX_JOBS.get(job_id)

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}
REJECTED_EXTENSIONS_WITH_HELP = {
    ".doc": "Older Word format (.doc) is not supported. Please convert it to .docx before uploading.",
    ".rtf": "Rich Text Format (.rtf) is not supported. Please convert it to .pdf, .docx, .md, or .txt before uploading."
}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "text/plain",
    "text/markdown",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}



def _safe_filename(name: str) -> str:
    return Path(name).name


def verify_magic_bytes(contents: bytes, ext: str) -> bool:
    if ext == ".pdf":
        return contents.startswith(b"%PDF")
    if ext == ".docx":
        # DOCX files are zip files starting with PK
        return contents.startswith(b"PK\x03\x04")
    if ext in {".txt", ".md"}:
        try:
            # Plain text files must be decodeable as UTF-8 or ASCII
            contents[:2048].decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return False



# ── Background job (ARQ worker + local fallback) ──────────────────────────────

async def _execute_index_job(
    job_id: str,
    document_id: int,
    document_public_id: str,
    file_path: str,
) -> None:
    """
    Execute document indexing in an isolated AsyncSession.
    CPU-bound steps inside Indexer.index() are offloaded via asyncio.to_thread.
    """
    existing = await _get_job_state(job_id) or {"document_id": document_id}
    await _set_job_state(job_id, {**existing, "status": "running"})
    logger.info("[documents:index_start] job_id=%s document_id=%d", job_id, document_id)

    try:
        async with AsyncSessionLocal() as db:
            await Indexer(
                file_path=file_path,
                db_session=db,
                document_id=document_id,
                document_public_id=document_public_id,
            ).index()

        current = await _get_job_state(job_id) or existing
        await _set_job_state(job_id, {**current, "status": "completed"})
        logger.info("[documents:index_done] job_id=%s document_id=%d", job_id, document_id)

    except Exception as exc:
        logger.exception("[documents:index_failed] job_id=%s document_id=%d", job_id, document_id)
        current = await _get_job_state(job_id) or existing
        await _set_job_state(job_id, {**current, "status": "failed", "error": str(exc)})
        # Mark document as failed in DB
        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(models.Document).where(models.Document.id == document_id)
                )
                doc = result.scalars().first()
                if doc:
                    doc.status = "failed"
                    await db.commit()
        except Exception:
            pass


async def run_index_job(
    ctx: dict,
    job_id: str,
    document_id: int,
    document_public_id: str,
    file_path: str,
) -> None:
    """ARQ Redis worker task entrypoint."""
    await _execute_index_job(job_id, document_id, document_public_id, file_path)


class WorkerSettings:
    """ARQ worker settings: run with `uv run arq backend.api.routes.documents.WorkerSettings`."""
    functions = [run_index_job]
    redis_settings = _get_redis_settings()
    max_jobs = 4
    job_timeout = 600


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: models.User = Depends(get_current_user),
    file: UploadFile = File(...),
    session_id: UUID | None = Form(None),
    _= Depends(require_document_quota)
):
    """Upload and index a PDF, Word, Markdown, or Text document."""
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing filename")
    
    # 1. Extension check
    ext = Path(file.filename).suffix.lower()
    if ext in REJECTED_EXTENSIONS_WITH_HELP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=REJECTED_EXTENSIONS_WITH_HELP[ext]
        )
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    # 2. MIME check
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported MIME type '{file.content_type}'. Allowed MIME types: {', '.join(sorted(ALLOWED_MIME_TYPES))}"
        )

    # 3. Check Content-Length header (if available) as a fast reject
    max_size_bytes = 30 * 1024 * 1024  # 30 MB
    content_length = file.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > max_size_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="File size exceeds the 30 MB limit (max 30 MB)"
                )
        except ValueError:
            pass

    if not settings.jina_key:
        raise HTTPException(
            status_code=500,
            detail="Missing JINA_KEY; required for embeddings during indexing",
        )

    safe_name = _safe_filename(file.filename)
    # Ensure name length fits in database column constraints
    if len(safe_name) > 200:
        name_path = Path(safe_name)
        stem = name_path.stem
        suffix = name_path.suffix
        safe_name = stem[:200 - len(suffix)] + suffix

    upload_dir = Path("data/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Read contents once for verification
    contents = await file.read()

    # 4. Empty file check
    if not contents or len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )

    # 5. File size check
    if len(contents) > max_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File size exceeds the 30 MB limit (max 30 MB)"
        )

    # 6. Magic bytes check
    if not verify_magic_bytes(contents, ext):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File contents do not match the declared file extension."
        )

    # 7. Generate safe filename (UUID/public_id based, never original filename on disk)
    public_id = uuid4().hex
    saved_path = upload_dir / f"{public_id}{ext}"
    saved_path.write_bytes(contents)
    logger.info("[documents:upload] user_id=%d filename=%s size_kb=%d ext=%s", current_user.id, safe_name, len(contents) // 1024, ext)

    # 8. Dry-run parser check to identify unreadable/corrupted files upfront
    if ext == ".docx":
        try:
            # Attempt to parse document structure
            _ = docx.Document(saved_path)
        except Exception as e:
            if saved_path.exists():
                saved_path.unlink()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Corrupted or invalid Word document (.docx). Please make sure it is a valid document. Error: {e}"
            )
    elif ext == ".pdf":
        try:
            reader = PdfReader(saved_path)
            total_pages = len(reader.pages)
        except Exception as e:
            if saved_path.exists():
                saved_path.unlink()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Corrupted or unreadable PDF file. Please make sure it is valid. Error: {e}"
            )

        try:
            validate_document_pages(num_pages=total_pages, role=current_user.role)
        except HTTPException:
            if saved_path.exists():
                saved_path.unlink()
            raise

    # Create Document row first so Chunk FK constraint is satisfied
    doc = models.Document(
        user_id=current_user.id,
        public_id = public_id,
        name=safe_name,
        file_path=str(saved_path),
        bm25_path = f"data/bm25/{public_id}_bm25.pkl",
        status="queued",
        mime_type=file.content_type,
        file_size_kb=len(contents) // 1024,
    )
    db.add(doc)                               
    await db.commit()
    await db.refresh(doc)

    if session_id:
        session_service = SessionService()
        
        # Verify the session exists and belongs to the user
        session = await session_service.get_session(session_id, db)
        if not session or session.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, 
                detail="Invalid session_id or unauthorized"
            )
            
        await session_service.link_document_to_session(session_id=session_id, document_id=doc.id, db=db)

    job_id = uuid4().hex
    await _set_job_state(
        job_id,
        {
            "status": "queued",
            "document_id": doc.id,
            "filename": safe_name,
            "path": str(saved_path),
        },
    )

    # Enqueue on Redis via ARQ; fall back to local asyncio task if Redis is unreachable
    try:
        pool = await _get_arq_pool()
        await pool.enqueue_job(
            "run_index_job",
            job_id,
            doc.id,
            doc.public_id,
            str(saved_path),
            _job_id=job_id,
        )
        logger.info("[documents:redis_enqueued] job_id=%s document_id=%d", job_id, doc.id)
    except Exception as exc:
        logger.warning(
            "[documents:redis_unavailable] job_id=%s error=%s — falling back to asyncio task",
            job_id,
            exc,
        )
        asyncio.create_task(
            _execute_index_job(job_id, doc.id, doc.public_id, str(saved_path))
        )

    return {
        "status": "queued",
        "job_id": job_id,
        "document_id": doc.public_id,
        "filename": safe_name,
    }


@router.get("/documents/quota", summary="Check document upload quota status")
async def get_document_quota(
    current_user: models.User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Returns the user's active document count, limit, and whether they can upload more."""
    result = await db.execute(
        select(func.count(models.Document.id)).where(
            models.Document.user_id == current_user.id,
            models.Document.deleted_at.is_(None),
        )
    )
    current_count = result.scalar() or 0
    limit = ROLE_DOCUMENT_LIMITS.get(current_user.role)
    remaining = max(0, limit - current_count) if limit is not None else None
    can_upload = limit is None or current_count < limit

    return {
        "role": current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role),
        "documents_count": current_count,
        "limit": limit,
        "remaining": remaining,
        "can_upload": can_upload,
    }


@router.get("/documents/all", response_model=DocumentListResponse)
async def list_documents(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: models.User = Depends(get_current_user)
):
    """List all indexed documents."""
    try:
        result = await db.execute(
            select(models.Document).where(models.Document.user_id == current_user.id)
        )
        docs = result.scalars().all()
        return DocumentListResponse(documents=[
            DocumentItem(name=doc.name, 
            public_id=doc.public_id, 
            chunk_count=doc.chunk_count,
            status=doc.status, 
            mime_type=doc.mime_type, 
            file_size_kb=doc.file_size_kb
            ) for doc in docs
        ])

    except Exception as exc:
        logger.exception("[documents:list_failed] user_id=%d", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Postgres unavailable: {exc}",
        )


@router.delete("/document/{public_id}", response_model=DocumentDeleteResponse)
async def delete_document(
    public_id: str, 
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: models.User = Depends(get_current_user)
):
    """Delete a document and its chunks."""
    result = await db.execute(
        select(models.Document).where(
            models.Document.public_id == public_id,
            models.Document.user_id == current_user.id
        )
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )
        
    
    # Store paths before deleting the DB row
    file_path = doc.file_path
    bm25_path = doc.bm25_path
    
    await db.delete(doc)
    await db.commit()
    logger.info("[documents:deleted] public_id=%s user_id=%d", public_id, current_user.id)
    
    # Clean up physical files
    if file_path and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception:
            pass
            
    if bm25_path and os.path.exists(bm25_path):
        try:
            os.remove(bm25_path)
        except Exception:
            pass

    return DocumentDeleteResponse(status="deleted", document=doc.name)

@router.post("/test-retrieval")
async def test_retrieval(
    document_id: int,
    query: str,
    db: AsyncSession = Depends(get_db)
):
    retriever = Retriever(
        document_ids=[document_id],
        db=db
    )

    result = await retriever.similarity_search(query)

    return result

@router.post("/test-answer")
async def test_answer(
    document_id: int,
    query: str,
    db: AsyncSession = Depends(get_db)
):
    retriever = Retriever(
        document_ids=[document_id],
        db=db
    )

    return await retriever.answer(query)

@router.get("/documents/status/{job_id}")
async def get_indexing_status(job_id: str):
    """Stream indexing job progress via Server-Sent Events."""
    async def event_generator():
        while True:
            job = await _get_job_state(job_id)
            if not job:
                yield f"data: {json.dumps({'status': 'failed', 'error': 'Job not found'})}\n\n"
                break
            
            # Yield current status
            yield f"data: {json.dumps({'job_id': job_id, 'status': job['status'], 'document_id': job.get('document_id'), 'filename': job.get('filename'), 'error': job.get('error')})}\n\n"
            
            if job["status"] in ["completed", "failed"]:
                break
                
            await asyncio.sleep(1)
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")