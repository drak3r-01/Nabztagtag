"""The key that accepts updates of the rabbit's firmware. Keep it off the server.
  sign.py keygen <directory>             writes update.key (secret) and update.pub
  sign.py sign <update.key> app.bin out  what to drop in the server's page
Needs pip install cryptography."""
import os, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

def new(path, data):  # never over an existing key: losing it cannot be undone
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(data)

if len(sys.argv) == 3 and sys.argv[1] == "keygen":
    key = Ed25519PrivateKey.generate()
    new(sys.argv[2] + "/update.key", key.private_bytes_raw())
    new(sys.argv[2] + "/update.pub", key.public_key().public_bytes_raw())
elif len(sys.argv) == 5 and sys.argv[1] == "sign":
    key = Ed25519PrivateKey.from_private_bytes(open(sys.argv[2], "rb").read())
    slot = open(sys.argv[3], "rb").read()
    if slot[:4] != b"NAB1":
        sys.exit("not an app slot: build it with app/build.sh")
    open(sys.argv[4], "wb").write(slot + key.sign(slot))
else:
    sys.exit(__doc__)
