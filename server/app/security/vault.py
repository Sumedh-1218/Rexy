"""Windows DPAPI or account-keyed encryption on Unix. Only ciphertext goes to disk."""
import ctypes as ct
import json
import os
from pathlib import Path
import tempfile


class Blob(ct.Structure):
    _fields_ = [("length", ct.c_uint32), ("data", ct.c_void_p)]


def protect(raw: bytes, decrypt=False):
    if os.name != "nt":
        raise OSError("Live Google credentials require Windows DPAPI.")
    buffer = ct.create_string_buffer(raw)
    src, dest = Blob(len(raw), ct.addressof(buffer)), Blob()
    api = ct.WinDLL("crypt32", use_last_error=True)
    call = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not call(ct.byref(src), None, None, None, None, 1, ct.byref(dest)):
        raise OSError("Windows could not access the Rexy vault.")
    try:
        return ct.string_at(dest.data, dest.length)
    finally:
        ct.memset(ct.addressof(buffer), 0, len(buffer))
        ct.memset(dest.data, 0, dest.length)
        ct.windll.kernel32.LocalFree(ct.c_void_p(dest.data))


def system_keys():
    # Do not auto-select third party "plaintext" keyring adapters.
    import sys
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
    elif sys.platform.startswith("linux"):
        from keyring.backends.SecretService import Keyring
    else:
        raise OSError("No supported system keyring.")
    return Keyring()


class Vault:
    """Keep Windows files compatible. On Unix bind each vault to a single key source."""
    service = "Rexy.Google.v1"

    def __init__(self, root=None, *, keys=None):
        self.windows = os.name == "nt"
        root = Path(root or ((os.environ.get("LOCALAPPDATA") or Path.home()) if self.windows
                             else Path.home()/".local"/"share"))
        self.path = root/"Rexy"/("google.dpapi" if self.windows else "google.enc")
        self.keys = keys

    def cipher(self, kind, create=False):
        from cryptography.fernet import Fernet
        if kind == b"local":
            import warnings
            warnings.warn("Using encrypted local vault with external key. Keep the key separate from the vault.",
                          RuntimeWarning, stacklevel=2)
            return Fernet(os.environ["REXY_VAULT_KEY"].encode("ascii"))
        if kind != b"os":
            raise ValueError("Unsupported vault.")
        keys = self.keys or system_keys()
        key = keys.get_password(self.service, "encryption")
        if key is None and create:
            keys.set_password(self.service, "encryption", Fernet.generate_key().decode("ascii"))
            key = keys.get_password(self.service, "encryption")
        if not key:
            raise OSError("No encryption key available.")
        return Fernet(key.encode("ascii"))

    def read(self):
        if not self.path.exists():
            return {}
        try:
            raw = self.path.read_bytes()
            if self.windows:
                plain = protect(raw, True)
            else:
                kind, data = raw.split(b":", 1)
                plain = self.cipher(kind).decrypt(data)
            return json.loads(plain)
        except Exception:
            raise OSError("Vault cannot be unlocked with this account or key.") from None

    def prepare(self):
        if self.windows:
            return
        try:
            if self.path.exists():
                self.read()
                return
            kind = b"local" if os.getenv("REXY_VAULT_KEY") else b"os"
            self.cipher(kind, True)
        except Exception:
            raise OSError("Unlock Secret Service or Keychain, or provide a separate vault key.") from None

    def write(self, grants):
        if not grants:
            self.path.unlink(missing_ok=True)
            return
        raw = json.dumps(grants).encode()
        try:
            if self.windows:
                encrypted = protect(raw)
            else:
                new = not self.path.exists()
                if new:
                    kind = b"local" if os.getenv("REXY_VAULT_KEY") else b"os"
                else:
                    self.read()  # Refuse to overwrite a locked or corrupted vault.
                    kind = self.path.read_bytes().split(b":", 1)[0]
                encrypted = kind + b":" + self.cipher(kind, new).encrypt(raw)
            self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as fp:
                try:
                    fp.write(encrypted)
                    fp.flush()
                    os.fsync(fp.fileno())
                    fp.close()
                    os.replace(fp.name, self.path)
                finally:
                    fp.close()
                    Path(fp.name).unlink(missing_ok=True)
        except Exception:
            raise OSError("Encrypted vault write failed.") from None
