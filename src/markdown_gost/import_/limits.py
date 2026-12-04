"""Resource limits for DOCX and PDF imports."""

from dataclasses import dataclass, fields

from .errors import ImportLimitError

_MIB = 1024 * 1024


@dataclass(frozen=True)
class ImportLimits:
    max_archive_bytes: int = 64 * _MIB
    max_entries: int = 4096
    max_member_bytes: int = 32 * _MIB
    max_expanded_bytes: int = 128 * _MIB
    max_markdown_bytes: int = 16 * _MIB
    max_diagnostic_bytes: int = _MIB
    max_media_bytes: int = 64 * _MIB

    def __post_init__(self) -> None:
        for field in fields(self):
            if getattr(self, field.name) <= 0:
                raise ValueError(f"{field.name} must be positive")


def check_limit(name: str, size: int, maximum: int) -> None:
    if size > maximum:
        raise ImportLimitError(f"{name} exceed import limit of {maximum}")
