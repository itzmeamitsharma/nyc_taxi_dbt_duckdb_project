"""File download behavior configuration data."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DownloadConfig:
    """Settings controlling downloaded file names and HTTP behavior."""

    file_prefix: str
    request_timeout_sec: int
    chunk_size_bytes: int
