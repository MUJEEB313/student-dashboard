"""Admin login. Only a salted hash is stored here, never the password.

To change the login: .venv/bin/python auth.py   (then paste the printed lines below)
"""
import hashlib
import hmac
import sys

USER = "admin"
SALT = "ad00d3f322fe3b54cc25cd0dbbeae49d"
HASH = "7cf3c722fcd9caee7b51c846e038d5a0576d6f7ec07da53f95bfa3ff35a8c465"
ROUNDS = 300_000


def _hash(password, salt):
    pw, salt = password.encode(), bytes.fromhex(salt)
    try:
        return hashlib.pbkdf2_hmac("sha256", pw, salt, ROUNDS).hex()
    except AttributeError:  # Python in the browser has no OpenSSL: same algorithm by hand
        key = (hashlib.sha256(pw).digest() if len(pw) > 64 else pw).ljust(64, b"\0")
        inner = hashlib.sha256(bytes(b ^ 0x36 for b in key))
        outer = hashlib.sha256(bytes(b ^ 0x5C for b in key))

        def mac(msg):
            i, o = inner.copy(), outer.copy()
            i.update(msg)
            o.update(i.digest())
            return o.digest()

        u = mac(salt + b"\0\0\0\1")
        total = int.from_bytes(u, "big")
        for _ in range(ROUNDS - 1):
            u = mac(u)
            total ^= int.from_bytes(u, "big")
        return total.to_bytes(32, "big").hex()


def check(user, password):
    ok = hmac.compare_digest(_hash(password, SALT), HASH)
    return hmac.compare_digest(user.strip().encode(), USER.encode()) and ok


if __name__ == "__main__":
    import getpass
    import secrets
    s = secrets.token_hex(16)
    print(f'SALT = "{s}"\nHASH = "{_hash(getpass.getpass("New password: "), s)}"', file=sys.stdout)
