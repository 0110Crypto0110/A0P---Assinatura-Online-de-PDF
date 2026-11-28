"""Gera o par de chaves ES256 do JWT em keys/. Uso: python scripts/generate_keys.py"""
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

os.makedirs("keys", exist_ok=True)
key = ec.generate_private_key(ec.SECP256R1())
with open("keys/jwt_private.pem", "wb") as f:
    f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption()))
os.chmod("keys/jwt_private.pem", 0o600)
with open("keys/jwt_public.pem", "wb") as f:
    f.write(key.public_key().public_bytes(serialization.Encoding.PEM,
                                          serialization.PublicFormat.SubjectPublicKeyInfo))
print("Chaves geradas em keys/ (já ignoradas pelo git).")
