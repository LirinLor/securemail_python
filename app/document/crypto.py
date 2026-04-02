"""
Cryptographic operations: RSA-2048, SHA256withRSA, AES-256/GCM, PBKDF2.

Mirrors the Java Document Service crypto — same algorithms, same key sizes,
same hybrid encryption approach. Uses the `cryptography` library instead of JCA/JCE.
"""

import base64
import os
import struct
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding as asym_padding
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

RSA_KEY_SIZE = 2048
AES_KEY_SIZE = 32  # 256 bits
IV_SIZE = 12       # 96 bits for GCM
SALT_SIZE = 16
PBKDF2_ITERATIONS = 65536


# ── RSA Key Generation ───────────────────────────────────────────────

def generate_rsa_keypair() -> tuple[bytes, bytes]:
    """Generate RSA-2048 key pair. Returns (private_key_pem, public_key_pem)."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=RSA_KEY_SIZE)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private_pem, public_pem


# ── Private Key Encryption with Password (PBKDF2 + AES-256/GCM) ─────

def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=AES_KEY_SIZE, salt=salt, iterations=PBKDF2_ITERATIONS)
    return kdf.derive(password.encode())


def encrypt_private_key(private_pem: bytes, password: str) -> str:
    """Encrypt private key PEM with password. Returns base64(salt || iv || ciphertext)."""
    salt = os.urandom(SALT_SIZE)
    iv = os.urandom(IV_SIZE)
    key = _derive_key(password, salt)
    ciphertext = AESGCM(key).encrypt(iv, private_pem, None)
    return base64.b64encode(salt + iv + ciphertext).decode()


def decrypt_private_key(encrypted_b64: str, password: str) -> bytes:
    """Decrypt private key. Returns PEM bytes."""
    raw = base64.b64decode(encrypted_b64)
    salt = raw[:SALT_SIZE]
    iv = raw[SALT_SIZE : SALT_SIZE + IV_SIZE]
    ciphertext = raw[SALT_SIZE + IV_SIZE :]
    key = _derive_key(password, salt)
    return AESGCM(key).decrypt(iv, ciphertext, None)


# ── Digital Signature (SHA256withRSA) ────────────────────────────────

def sign_data(data: bytes, private_pem: bytes) -> bytes:
    """Sign data with RSA private key using SHA256. Returns raw signature bytes."""
    private_key = serialization.load_pem_private_key(private_pem, password=None)
    return private_key.sign(data, asym_padding.PKCS1v15(), hashes.SHA256())


def verify_signature(data: bytes, signature: bytes, public_pem: bytes) -> bool:
    """Verify RSA signature. Returns True if valid."""
    public_key = serialization.load_pem_public_key(public_pem)
    try:
        public_key.verify(signature, data, asym_padding.PKCS1v15(), hashes.SHA256())
        return True
    except Exception:
        return False


# ── Hybrid Encryption (AES-256/GCM + RSA/OAEP) ─────────────────────

@dataclass
class EncryptionResult:
    encrypted_data: bytes
    iv: bytes
    encrypted_aes_key: bytes


def hybrid_encrypt(data: bytes, recipient_public_pem: bytes) -> EncryptionResult:
    """Encrypt data with random AES key, wrap AES key with recipient's RSA public key."""
    aes_key = os.urandom(AES_KEY_SIZE)
    iv = os.urandom(IV_SIZE)
    encrypted_data = AESGCM(aes_key).encrypt(iv, data, None)

    public_key = serialization.load_pem_public_key(recipient_public_pem)
    encrypted_aes_key = public_key.encrypt(
        aes_key,
        asym_padding.OAEP(
            mgf=asym_padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    return EncryptionResult(encrypted_data=encrypted_data, iv=iv, encrypted_aes_key=encrypted_aes_key)


def hybrid_decrypt(encrypted_data: bytes, iv: bytes, encrypted_aes_key: bytes, private_pem: bytes) -> bytes:
    """Decrypt: unwrap AES key with RSA, then decrypt data with AES-GCM."""
    private_key = serialization.load_pem_private_key(private_pem, password=None)
    aes_key = private_key.decrypt(
        encrypted_aes_key,
        asym_padding.OAEP(
            mgf=asym_padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    return AESGCM(aes_key).decrypt(iv, encrypted_data, None)


# ── Composite File Format ────────────────────────────────────────────
# Layout: [iv_len:4][iv][aes_key_len:4][encrypted_aes_key][encrypted_data]
# Same format as the Java implementation for interoperability.

def pack_encrypted_file(result: EncryptionResult) -> bytes:
    """Pack encryption result into a single composite file."""
    return (
        struct.pack(">I", len(result.iv))
        + result.iv
        + struct.pack(">I", len(result.encrypted_aes_key))
        + result.encrypted_aes_key
        + result.encrypted_data
    )


def unpack_encrypted_file(data: bytes) -> tuple[bytes, bytes, bytes]:
    """Unpack composite file into (iv, encrypted_aes_key, encrypted_data)."""
    offset = 0
    (iv_len,) = struct.unpack(">I", data[offset : offset + 4])
    offset += 4
    iv = data[offset : offset + iv_len]
    offset += iv_len
    (key_len,) = struct.unpack(">I", data[offset : offset + 4])
    offset += 4
    encrypted_aes_key = data[offset : offset + key_len]
    offset += key_len
    encrypted_data = data[offset:]
    return iv, encrypted_aes_key, encrypted_data
