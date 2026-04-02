import base64
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.document import crypto
from app.document.models import AuditLog, Document, UserKey
from app.document.schemas import (
    AuditRecordDTO,
    DocumentDTO,
    PublicKeyDTO,
    SignatureResultDTO,
    VerificationResultDTO,
)
from app.exceptions import ConflictError, ForbiddenError, NotFoundError

DEFAULT_PASSWORD = "default-password"  # same as Java version (dev only)


def _storage_path() -> Path:
    return Path(settings.storage_path)


def _doc_to_dto(doc: Document) -> DocumentDTO:
    return DocumentDTO(
        id=doc.id,
        owner_id=doc.owner_id,
        filename=doc.original_filename,
        status=doc.status,
        signature=doc.signature,
        sender_id=doc.sender_id,
        recipient_id=doc.recipient_id,
        created_at=doc.created_at,
    )


def _audit(db: Session, user_id: uuid.UUID, document_id: uuid.UUID, operation: str, status: str, details: str | None = None):
    db.add(AuditLog(user_id=user_id, document_id=document_id, operation=operation, status=status, details=details))
    db.flush()


def _check_access(doc: Document, user_id: uuid.UUID, roles: list[str]):
    if "ADMIN" in roles or "AUDITOR" in roles:
        return
    if doc.owner_id != user_id:
        raise ForbiddenError("Access denied to this document")


# ── Key Management ───────────────────────────────────────────────────

def generate_key_pair(db: Session, user_id: uuid.UUID) -> PublicKeyDTO:
    if db.query(UserKey).filter(UserKey.user_id == user_id).first():
        raise ConflictError("Key pair already exists for this user")

    private_pem, public_pem = crypto.generate_rsa_keypair()
    encrypted_priv = crypto.encrypt_private_key(private_pem, DEFAULT_PASSWORD)

    key = UserKey(
        user_id=user_id,
        public_key_pem=public_pem.decode(),
        encrypted_private_key=encrypted_priv,
    )
    db.add(key)
    db.commit()
    db.refresh(key)
    return PublicKeyDTO(user_id=key.user_id, public_key_pem=key.public_key_pem, algorithm=key.algorithm, key_size=key.key_size)


def get_public_key(db: Session, user_id: uuid.UUID) -> PublicKeyDTO:
    key = db.query(UserKey).filter(UserKey.user_id == user_id).first()
    if not key:
        raise NotFoundError(f"No keys found for user {user_id}")
    return PublicKeyDTO(user_id=key.user_id, public_key_pem=key.public_key_pem, algorithm=key.algorithm, key_size=key.key_size)


def _load_private_key(db: Session, user_id: uuid.UUID) -> bytes:
    key = db.query(UserKey).filter(UserKey.user_id == user_id).first()
    if not key:
        raise NotFoundError(f"No keys found for user {user_id}")
    return crypto.decrypt_private_key(key.encrypted_private_key, DEFAULT_PASSWORD)


def _load_public_key_bytes(db: Session, user_id: uuid.UUID) -> bytes:
    key = db.query(UserKey).filter(UserKey.user_id == user_id).first()
    if not key:
        raise NotFoundError(f"No keys found for user {user_id}")
    return key.public_key_pem.encode()


# ── Document CRUD ────────────────────────────────────────────────────

def upload_document(db: Session, file: UploadFile, user_id: uuid.UUID) -> DocumentDTO:
    doc_id = uuid.uuid4()
    dir_path = _storage_path() / str(user_id)
    dir_path.mkdir(parents=True, exist_ok=True)
    file_path = dir_path / f"{doc_id}_{file.filename}"
    file_path.write_bytes(file.file.read())

    doc = Document(
        id=doc_id,
        owner_id=user_id,
        original_filename=file.filename,
        file_path=str(file_path),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return _doc_to_dto(doc)


def list_documents(db: Session, user_id: uuid.UUID, roles: list[str], page: int = 0, size: int = 20) -> list[DocumentDTO]:
    q = db.query(Document)
    if "ADMIN" not in roles and "AUDITOR" not in roles:
        q = q.filter(Document.owner_id == user_id)
    docs = q.order_by(Document.created_at.desc()).offset(page * size).limit(size).all()
    return [_doc_to_dto(d) for d in docs]


def get_document(db: Session, doc_id: uuid.UUID, user_id: uuid.UUID, roles: list[str]) -> Document:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise NotFoundError(f"Document {doc_id} not found")
    _check_access(doc, user_id, roles)
    return doc


def download_file(doc: Document) -> tuple[Path, str]:
    """Returns (file_path, filename) for downloading."""
    path = Path(doc.decrypted_file_path or doc.file_path)
    if not path.exists():
        raise NotFoundError("File not found on disk")
    return path, doc.original_filename


# ── Crypto Operations ────────────────────────────────────────────────

def sign_document(db: Session, doc_id: uuid.UUID, user_id: uuid.UUID, roles: list[str]) -> SignatureResultDTO:
    doc = get_document(db, doc_id, user_id, roles)
    if doc.status != "CREATED":
        raise ConflictError(f"Document must be in CREATED status, got {doc.status}")

    file_data = Path(doc.file_path).read_bytes()
    private_pem = _load_private_key(db, user_id)
    sig_bytes = crypto.sign_data(file_data, private_pem)
    sig_b64 = base64.b64encode(sig_bytes).decode()

    doc.signature = sig_b64
    doc.sender_id = user_id
    doc.status = "SIGNED"
    doc.updated_at = datetime.now(timezone.utc)
    db.commit()

    _audit(db, user_id, doc_id, "SIGN", "SUCCESS")
    db.commit()

    return SignatureResultDTO(document_id=doc.id, signature=sig_b64, status="SIGNED")


def encrypt_document(db: Session, doc_id: uuid.UUID, recipient_id: uuid.UUID, user_id: uuid.UUID, roles: list[str]) -> DocumentDTO:
    doc = get_document(db, doc_id, user_id, roles)
    if doc.status != "SIGNED":
        raise ConflictError(f"Document must be SIGNED before encryption, got {doc.status}")

    file_data = Path(doc.file_path).read_bytes()
    recipient_pub = _load_public_key_bytes(db, recipient_id)
    result = crypto.hybrid_encrypt(file_data, recipient_pub)
    composite = crypto.pack_encrypted_file(result)

    enc_path = Path(doc.file_path).parent / f"{doc.id}_encrypted"
    enc_path.write_bytes(composite)

    doc.encrypted_file_path = str(enc_path)
    doc.recipient_id = recipient_id
    doc.status = "ENCRYPTED"
    doc.updated_at = datetime.now(timezone.utc)
    db.commit()

    _audit(db, user_id, doc_id, "ENCRYPT", "SUCCESS")
    db.commit()
    return _doc_to_dto(doc)


def decrypt_document(db: Session, doc_id: uuid.UUID, user_id: uuid.UUID, roles: list[str]) -> DocumentDTO:
    doc = get_document(db, doc_id, user_id, roles)
    if doc.status not in ("ENCRYPTED", "RECEIVED", "SENT"):
        raise ConflictError(f"Cannot decrypt document in status {doc.status}")

    enc_path = doc.encrypted_file_path or doc.file_path
    composite = Path(enc_path).read_bytes()
    iv, encrypted_aes_key, encrypted_data = crypto.unpack_encrypted_file(composite)
    private_pem = _load_private_key(db, user_id)
    plaintext = crypto.hybrid_decrypt(encrypted_data, iv, encrypted_aes_key, private_pem)

    dec_path = Path(doc.file_path).parent / f"{doc.id}_decrypted"
    dec_path.write_bytes(plaintext)

    doc.decrypted_file_path = str(dec_path)
    doc.status = "DECRYPTED"
    doc.updated_at = datetime.now(timezone.utc)
    db.commit()

    _audit(db, user_id, doc_id, "DECRYPT", "SUCCESS")
    db.commit()
    return _doc_to_dto(doc)


def verify_document(db: Session, doc_id: uuid.UUID, user_id: uuid.UUID, roles: list[str]) -> VerificationResultDTO:
    doc = get_document(db, doc_id, user_id, roles)
    if not doc.signature:
        raise ConflictError("Document has no signature to verify")

    file_path = doc.decrypted_file_path or doc.file_path
    file_data = Path(file_path).read_bytes()
    sig_bytes = base64.b64decode(doc.signature)
    signer_id = doc.sender_id or doc.owner_id
    public_pem = _load_public_key_bytes(db, signer_id)
    valid = crypto.verify_signature(file_data, sig_bytes, public_pem)

    doc.status = "VERIFIED" if valid else "FAILED"
    doc.updated_at = datetime.now(timezone.utc)
    db.commit()

    _audit(db, user_id, doc_id, "VERIFY", "SUCCESS" if valid else "FAILED")
    db.commit()
    return VerificationResultDTO(document_id=doc.id, valid=valid, status=doc.status)


# ── Send Workflow (sign → encrypt → email) ───────────────────────────

def send_document(
    db: Session,
    doc_id: uuid.UUID,
    recipient_id: uuid.UUID,
    recipient_email: str,
    user_id: uuid.UUID,
    roles: list[str],
) -> DocumentDTO:
    from app.email.service import enqueue_email

    doc = get_document(db, doc_id, user_id, roles)

    # Step 1: Sign if needed
    if doc.status == "CREATED":
        sign_document(db, doc_id, user_id, roles)
        doc = db.query(Document).filter(Document.id == doc_id).first()

    # Step 2: Encrypt if needed
    if doc.status == "SIGNED":
        encrypt_document(db, doc_id, recipient_id, user_id, roles)
        doc = db.query(Document).filter(Document.id == doc_id).first()

    # Step 3: Enqueue email
    if doc.status == "ENCRYPTED":
        enc_data = Path(doc.encrypted_file_path).read_bytes()
        attachment_b64 = base64.b64encode(enc_data).decode()
        enqueue_email(
            db=db,
            document_id=doc.id,
            recipient_email=recipient_email,
            sender_email=settings.mail_username,
            subject=f"SecureMail: {doc.original_filename}",
            attachment_data=attachment_b64,
            attachment_filename=doc.original_filename,
        )
        doc.status = "SENT"
        doc.updated_at = datetime.now(timezone.utc)
        db.commit()

    return _doc_to_dto(doc)


# ── Incoming Document (from email) ───────────────────────────────────

def register_incoming(db: Session, from_address: str, message_id: str, attachment_b64: str, filename: str) -> DocumentDTO:
    incoming_dir = _storage_path() / "incoming"
    incoming_dir.mkdir(parents=True, exist_ok=True)
    doc_id = uuid.uuid4()
    file_path = incoming_dir / f"{doc_id}_{filename}"
    file_path.write_bytes(base64.b64decode(attachment_b64))

    doc = Document(
        id=doc_id,
        original_filename=filename,
        file_path=str(file_path),
        status="RECEIVED",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return _doc_to_dto(doc)


# ── Audit Data ───────────────────────────────────────────────────────

def get_audit_data(db: Session, from_dt: datetime, to_dt: datetime) -> list[AuditRecordDTO]:
    logs = db.query(AuditLog).filter(AuditLog.created_at.between(from_dt, to_dt)).all()
    return [AuditRecordDTO.model_validate(log) for log in logs]
