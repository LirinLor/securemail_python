import uuid
from datetime import datetime

from fastapi import APIRouter, File, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.dependencies import CurrentUser, DbSession
from app.document import service
from app.document.schemas import (
    AuditRecordDTO,
    DocumentDTO,
    PublicKeyDTO,
    SignatureResultDTO,
    VerificationResultDTO,
)

router = APIRouter()


# ── Document CRUD ────────────────────────────────────────────────────

@router.post("/documents/upload", response_model=DocumentDTO, status_code=status.HTTP_201_CREATED)
def upload(file: UploadFile = File(...), db: DbSession = None, user: CurrentUser = None):
    return service.upload_document(db, file, user["user_id"])


@router.get("/documents", response_model=list[DocumentDTO])
def list_docs(db: DbSession, user: CurrentUser, page: int = 0, size: int = 20):
    return service.list_documents(db, user["user_id"], user["roles"], page, size)


@router.get("/documents/{doc_id}/download")
def download(doc_id: uuid.UUID, db: DbSession, user: CurrentUser):
    doc = service.get_document(db, doc_id, user["user_id"], user["roles"])
    path, filename = service.download_file(doc)
    return FileResponse(str(path), filename=filename)


# ── Crypto Operations ────────────────────────────────────────────────

@router.post("/documents/{doc_id}/sign", response_model=SignatureResultDTO)
def sign(doc_id: uuid.UUID, db: DbSession, user: CurrentUser):
    return service.sign_document(db, doc_id, user["user_id"], user["roles"])


@router.post("/documents/{doc_id}/encrypt", response_model=DocumentDTO)
def encrypt(doc_id: uuid.UUID, recipient_id: uuid.UUID = Query(...), db: DbSession = None, user: CurrentUser = None):
    return service.encrypt_document(db, doc_id, recipient_id, user["user_id"], user["roles"])


@router.post("/documents/{doc_id}/decrypt", response_model=DocumentDTO)
def decrypt(doc_id: uuid.UUID, db: DbSession, user: CurrentUser):
    return service.decrypt_document(db, doc_id, user["user_id"], user["roles"])


@router.post("/documents/{doc_id}/verify", response_model=VerificationResultDTO)
def verify(doc_id: uuid.UUID, db: DbSession, user: CurrentUser):
    return service.verify_document(db, doc_id, user["user_id"], user["roles"])


@router.post("/documents/{doc_id}/send", response_model=DocumentDTO)
def send(
    doc_id: uuid.UUID,
    recipient_id: uuid.UUID = Query(...),
    recipient_email: str = Query(...),
    db: DbSession = None,
    user: CurrentUser = None,
):
    return service.send_document(db, doc_id, recipient_id, recipient_email, user["user_id"], user["roles"])


# ── Key Management ───────────────────────────────────────────────────

@router.post("/keys/generate", response_model=PublicKeyDTO, status_code=status.HTTP_201_CREATED)
def generate_keys(db: DbSession, user: CurrentUser):
    return service.generate_key_pair(db, user["user_id"])


@router.get("/keys/{user_id}/public", response_model=PublicKeyDTO)
def get_public_key(user_id: uuid.UUID, db: DbSession):
    return service.get_public_key(db, user_id)


# ── Internal (audit data for sync service) ───────────────────────────

@router.get("/internal/documents/audit", response_model=list[AuditRecordDTO], include_in_schema=False)
def get_audit(
    db: DbSession,
    from_date: str = Query(..., alias="from"),
    to_date: str = Query(..., alias="to"),
):
    from_dt = datetime.fromisoformat(from_date)
    to_dt = datetime.fromisoformat(to_date)
    return service.get_audit_data(db, from_dt, to_dt)
