import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit


COOKIE = "opsgraph_session"


@dataclass(frozen=True)
class AuthSettings:
    key: bytes = field(repr=False)
    origin: str
    ttl: int = 10 * 60

    @property
    def secure_cookie(self) -> bool:
        return self.origin.startswith("https://")

    @classmethod
    def from_env(cls):
        key = os.environ.get("OPSGRAPH_JWT_KEY", "")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", key):
            raise RuntimeError("Set OPSGRAPH_JWT_KEY to 32 random bytes encoded as 64 hex characters.")

        origin = os.environ.get("OPSGRAPH_ORIGIN", "http://127.0.0.1:5173")
        url = urlsplit(origin)
        if not (
            url.hostname and origin == f"{url.scheme}://{url.netloc}"
            and url.username is None and url.password is None
            and (url.scheme == "https" or (url.scheme == "http" and url.hostname in {
                "127.0.0.1", "localhost", "::1",
            }))
        ):
            raise RuntimeError("Set OPSGRAPH_ORIGIN to the exact HTTPS origin or a loopback HTTP origin.")

        return cls(bytes.fromhex(key), origin)
