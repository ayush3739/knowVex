"""
backend/api/routes/sessions.py

Session management API.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from sqlalchemy import select
from backend.api.deps import TokenUser, get_token_user, get_db
from backend.models.models import Document
from backend.services.session_service import SessionService
from backend.models.schemas import (
    SessionCreate,
    SessionList,
    MessageList,
    SessionDeleteResponse,
    DocumentListResponse,
    SessionRenameRequest
)

import logging

logger = logging.getLogger(__name__)

router = APIRouter()
_session_service = SessionService()

@router.post("/", response_model=SessionCreate, status_code=status.HTTP_201_CREATED)
async def create_session(
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new chat session."""
    result = await _session_service.create_session(user_id=current_user.id, db=db)
    logger.info("[sessions:created] user_id=%d", current_user.id)
    return result


@router.get("/", response_model=SessionList)
async def list_sessions(
    limit: int | None = None,
    offset: int | None = None,
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """List all sessions for the current user in recent order with optional pagination."""
    return await _session_service.list_sessions(
        user_id=current_user.id,
        db=db,
        limit=limit,
        offset=offset,
    )


@router.get("/{session_id}/history", response_model=MessageList)
async def get_session_history(
    session_id: UUID,
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """Get the full message history for a specific session."""
    # Note: In a production app, verify that the session belongs to current_user
    session = await _session_service.get_session(session_id=session_id, db=db)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
        
    return await _session_service.get_messages(session_id=session_id, db=db)


@router.delete("/{session_id}", response_model=SessionDeleteResponse)
async def delete_session(
    session_id: UUID,
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a specific session."""
    session = await _session_service.get_session(session_id=session_id, db=db)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
        
    logger.info("[sessions:deleted] session_id=%s user_id=%d", session_id, current_user.id)
    return await _session_service.delete_session(session_id=session_id, db=db)


@router.get("/{session_id}/documents", response_model=DocumentListResponse)
async def get_session_documents(
    session_id: UUID,
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all documents linked to a specific session."""
    session = await _session_service.get_session(session_id=session_id, db=db)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
        
    return await _session_service.get_session_documents_full(session_id=session_id, db=db)


@router.post("/{session_id}/documents/{document_public_id}", status_code=status.HTTP_200_OK)
async def link_document_to_session(
    session_id: UUID,
    document_public_id: str,
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """Explicitly link an existing document to a session using its public ID."""
    session = await _session_service.get_session(session_id=session_id, db=db)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
        
    
    
    result = await db.execute(
        select(Document).where(Document.public_id == document_public_id, Document.user_id == current_user.id)
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Link the document
    await _session_service.link_document_to_session(session_id=session_id, document_id=doc.id, db=db)
    return {"status": "linked", "session_id": str(session_id), "document_public_id": document_public_id}


@router.delete("/{session_id}/documents/{document_public_id}", status_code=status.HTTP_200_OK)
async def unlink_document_from_session(
    session_id: UUID,
    document_public_id: str,
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """Explicitly unlink an existing document from a session using its public ID."""
    session = await _session_service.get_session(session_id=session_id, db=db)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
        
    result = await db.execute(
        select(Document).where(Document.public_id == document_public_id, Document.user_id == current_user.id)
    )
    doc = result.scalars().first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Unlink the document
    await _session_service.unlink_document_from_session(session_id=session_id, document_id=doc.id, db=db)
    return {"status": "unlinked", "session_id": str(session_id), "document_public_id": document_public_id}


@router.post("/{session_id}/rename", status_code=status.HTTP_200_OK)
async def rename_session(
    session_id: UUID,
    request: SessionRenameRequest,
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db)
):
    """Rename a specific chat session."""
    session = await _session_service.get_session(session_id=session_id, db=db)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
        
    updated = await _session_service.rename_session(session_id=session_id, new_name=request.name, db=db)
    logger.info("[sessions:renamed] session_id=%s name=%s", session_id, request.name)
    return {"status": "renamed", "session_id": str(session_id), "new_name": updated.title}
