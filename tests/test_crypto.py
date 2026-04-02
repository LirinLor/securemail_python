"""Unit tests for crypto module — no database needed."""

from app.document.crypto import (
    decrypt_private_key,
    encrypt_private_key,
    generate_rsa_keypair,
    hybrid_decrypt,
    hybrid_encrypt,
    pack_encrypted_file,
    sign_data,
    unpack_encrypted_file,
    verify_signature,
)


def test_rsa_keypair_generation():
    private_pem, public_pem = generate_rsa_keypair()
    assert b"BEGIN PRIVATE KEY" in private_pem
    assert b"BEGIN PUBLIC KEY" in public_pem


def test_private_key_encryption_roundtrip():
    private_pem, _ = generate_rsa_keypair()
    encrypted = encrypt_private_key(private_pem, "test-password")
    decrypted = decrypt_private_key(encrypted, "test-password")
    assert decrypted == private_pem


def test_sign_and_verify():
    private_pem, public_pem = generate_rsa_keypair()
    data = b"Hello, SecureMail!"
    signature = sign_data(data, private_pem)
    assert verify_signature(data, signature, public_pem)
    assert not verify_signature(b"tampered", signature, public_pem)


def test_hybrid_encrypt_decrypt():
    private_pem, public_pem = generate_rsa_keypair()
    original = b"Secret document content" * 100  # ~2.3 KB
    result = hybrid_encrypt(original, public_pem)
    decrypted = hybrid_decrypt(result.encrypted_data, result.iv, result.encrypted_aes_key, private_pem)
    assert decrypted == original


def test_composite_file_pack_unpack():
    private_pem, public_pem = generate_rsa_keypair()
    original = b"Pack test data"
    result = hybrid_encrypt(original, public_pem)
    packed = pack_encrypted_file(result)
    iv, aes_key, enc_data = unpack_encrypted_file(packed)
    decrypted = hybrid_decrypt(enc_data, iv, aes_key, private_pem)
    assert decrypted == original
