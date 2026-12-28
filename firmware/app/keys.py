"""A throwaway key pair for the tests:  keys.py <directory>"""
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
k = Ed25519PrivateKey.generate()
open(sys.argv[1] + "/server.key", "wb").write(k.private_bytes_raw())
open(sys.argv[1] + "/server.pub", "wb").write(k.public_key().public_bytes_raw())
