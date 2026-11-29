"""Email delivery configuration data."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SmtpConfig:
    """SMTP connection and recipient settings."""

    host: str = "localhost"
    port: int = 1025
    user: str = ""
    password: str = ""
    recipient: str = "dev@localhost"

    @property
    def is_local(self) -> bool:
        return self.host in ("localhost", "127.0.0.1")

    @property
    def sender(self) -> str:
        return self.user or "taxiflow@localhost"