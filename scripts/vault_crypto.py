#!/usr/bin/env python3
"""
AES-256-CTR + HMAC-SHA256 (Encrypt-then-MAC) + Gzip Vault Compiler
==================================================================
Encrypts private reference-book-derived JSON payloads (KFBG 2003 ferns,
English botanical glossary, Latin etymology & flower lore) into compact
authenticated binary `.enc` files that can be decrypted in the browser
(both HTTPS and LAN HTTP) only after the user unlocks with their secret phrase.

Wire format ("HKFV1"):
  [0..5]   Magic      : b"HKFV1" (5 bytes)
  [5..21]  Salt       : 16 bytes (shared build salt stored in gitignored Reference/.vault_salt.hex)
  [21..37] IV/Nonce   : 16 bytes (fresh os.urandom(16) per file)
  [37..69] MAC        : 32 bytes HMAC-SHA256(mac_key, magic + salt + iv + ciphertext)
  [69..]   Ciphertext : AES-256-CTR(enc_key, iv, gzip(json_utf8))

Key derivation:
  master_key (64 bytes) = PBKDF2-HMAC-SHA256(passphrase_utf8, salt, 60_000, 64)
  enc_key = master_key[0:32]
  mac_key = master_key[32:64]
"""
from __future__ import annotations

import gzip
import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = b"HKFV1"
PBKDF2_ITERS = 60_000

ROOT_DIR = Path(__file__).resolve().parent.parent
KEY_FILE = ROOT_DIR / "Reference" / ".vault_key.txt"
SALT_FILE = ROOT_DIR / "Reference" / ".vault_salt.hex"


def load_vault_passphrase(key_file: Path = KEY_FILE) -> str:
    env_pw = os.environ.get("HK_FLORA_VAULT_KEY", "").strip()
    if env_pw:
        return env_pw
    if not key_file.exists():
        raise FileNotFoundError(
            f"Missing local vault passphrase file: {key_file}. "
            "Create it locally (ignored by .gitignore) or set HK_FLORA_VAULT_KEY."
        )
    pw = key_file.read_text(encoding="utf-8").strip()
    if not pw:
        raise ValueError(f"Vault passphrase file {key_file} is empty!")
    return pw


def load_or_create_vault_salt(salt_file: Path = SALT_FILE) -> bytes:
    if salt_file.exists():
        raw = bytes.fromhex(salt_file.read_text(encoding="ascii").strip())
        if len(raw) == 16:
            return raw
    salt = os.urandom(16)
    salt_file.parent.mkdir(parents=True, exist_ok=True)
    salt_file.write_text(salt.hex() + "\n", encoding="ascii")
    return salt


def derive_keys(passphrase: str, salt: bytes) -> tuple[bytes, bytes]:
    master = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, PBKDF2_ITERS, dklen=64)
    return master[:32], master[32:]


def encrypt_bytes(plaintext: bytes, enc_key: bytes, mac_key: bytes, salt: bytes) -> bytes:
    iv = os.urandom(16)
    compressed = gzip.compress(plaintext, compresslevel=6, mtime=0)
    cipher = Cipher(algorithms.AES(enc_key), modes.CTR(iv))
    encryptor = cipher.encryptor()
    ct = encryptor.update(compressed) + encryptor.finalize()
    mac = hmac.new(mac_key, MAGIC + salt + iv + ct, hashlib.sha256).digest()
    return MAGIC + salt + iv + mac + ct


def decrypt_bytes(blob: bytes, passphrase: str) -> bytes:
    if len(blob) < 69 or blob[:5] != MAGIC:
        raise ValueError("Invalid vault blob header")
    salt = blob[5:21]
    iv = blob[21:37]
    mac = blob[37:69]
    ct = blob[69:]
    enc_key, mac_key = derive_keys(passphrase, salt)
    expected_mac = hmac.new(mac_key, MAGIC + salt + iv + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected_mac):
        raise ValueError("Vault authentication failed (wrong passphrase or tampered data)")
    cipher = Cipher(algorithms.AES(enc_key), modes.CTR(iv))
    decryptor = cipher.decryptor()
    compressed = decryptor.update(ct) + decryptor.finalize()
    return gzip.decompress(compressed)


def encrypt_json_to_vault(obj: Any, out_path: Path, enc_key: bytes, mac_key: bytes, salt: bytes) -> int:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    blob = encrypt_bytes(raw, enc_key, mac_key, salt)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(blob)
    return len(blob)


def decrypt_vault_to_json(in_path: Path, passphrase: str) -> Any:
    raw = decrypt_bytes(in_path.read_bytes(), passphrase)
    return json.loads(raw.decode("utf-8"))


if __name__ == "__main__":
    pw = load_vault_passphrase()
    salt = load_or_create_vault_salt()
    ek, mk = derive_keys(pw, salt)
    sample = {"ok": True, "msg": "香港植物誌密文金庫自測通過"}
    blob = encrypt_bytes(json.dumps(sample, ensure_ascii=False).encode("utf-8"), ek, mk, salt)
    out = json.loads(decrypt_bytes(blob, pw).decode("utf-8"))
    assert out == sample
    try:
        decrypt_bytes(blob, "wrong passphrase")
        raise AssertionError("Wrong passphrase should fail!")
    except ValueError:
        pass
    print(f"PASS: vault_crypto.py self-test OK! (salt={salt.hex()[:8]}..., blob={len(blob)} bytes)")
