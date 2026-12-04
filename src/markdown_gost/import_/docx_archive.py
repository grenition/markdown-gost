"""Normalize ZIP data before handing a DOCX to an XML or document parser."""

import os
import struct
import zipfile
import zlib
from pathlib import Path
from typing import IO
from zipfile import ZIP64_LIMIT, ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from .errors import PandocError
from .limits import ImportLimits, check_limit

_CHUNK_SIZE = 64 * 1024
_DIRECTORY_ENTRY = struct.Struct("<4s24xHHH12x")


def _check_entry_count(source: IO[bytes], maximum: int) -> None:
    # Use the same ZIP64 and concatenated-archive offsets as ZipFile.
    footer = zipfile._EndRecData(source)  # type: ignore[attr-defined]
    if footer is None:
        raise BadZipFile("Missing ZIP directory")
    signature, _, _, _, _, directory_size, _, _, _, directory_end = footer
    if signature == b"PK\x06\x06":
        # Older Python versions report the regular footer offset for ZIP64.
        source.seek(directory_end)
        if source.read(4) == b"PK\x05\x06":
            directory_end -= zipfile.sizeEndCentDir64 + zipfile.sizeEndCentDir64Locator  # type: ignore[attr-defined]
    position = directory_end - directory_size
    if position < 0:
        raise BadZipFile("Invalid ZIP directory offset")
    source.seek(position)
    count = 0
    while position < directory_end:
        header = source.read(_DIRECTORY_ENTRY.size)
        if len(header) != _DIRECTORY_ENTRY.size:
            raise BadZipFile("Incomplete ZIP directory entry")
        entry_signature, name_size, extra_size, comment_size = _DIRECTORY_ENTRY.unpack(header)
        if entry_signature != b"PK\x01\x02":
            raise BadZipFile("Invalid ZIP directory entry")
        count += 1
        check_limit("DOCX ZIP entries", count, maximum)
        position = source.seek(name_size + extra_size + comment_size, os.SEEK_CUR)
    if position != directory_end:
        raise BadZipFile("Incorrect ZIP directory size")


def normalize_docx(source: Path, target: Path, limits: ImportLimits) -> None:
    with source.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        check_limit("DOCX archive bytes", size, limits.max_archive_bytes)
        try:
            _check_entry_count(stream, limits.max_entries)
            with ZipFile(stream) as archive:
                _copy_archive(archive, target, limits)
        except PandocError:
            raise
        except (BadZipFile, EOFError, RuntimeError, ValueError, zlib.error) as exc:
            raise PandocError("Invalid DOCX archive") from exc


def _copy_archive(archive: ZipFile, target: Path, limits: ImportLimits) -> None:
    entries = archive.infolist()
    check_limit("DOCX ZIP entries", len(entries), limits.max_entries)
    if len({entry.filename for entry in entries}) != len(entries):
        raise PandocError("DOCX archive has duplicate entries")
    for entry in entries:
        check_limit("DOCX member bytes", entry.file_size, limits.max_member_bytes)
        if entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
            raise PandocError("DOCX archive has an unsupported compression method")
    check_limit(
        "DOCX expanded bytes",
        sum(entry.file_size for entry in entries),
        limits.max_expanded_bytes,
    )

    # Generate fresh ZIP headers so all readers see the bytes checked here.
    expanded_bytes = 0
    with ZipFile(target, "w", ZIP_DEFLATED, compresslevel=1) as output:
        for entry in entries:
            member_bytes = 0
            with (
                archive.open(entry) as incoming,
                output.open(
                    entry.filename, "w", force_zip64=entry.file_size >= ZIP64_LIMIT
                ) as outgoing,
            ):
                while chunk := incoming.read(_CHUNK_SIZE):
                    member_bytes += len(chunk)
                    expanded_bytes += len(chunk)
                    check_limit("DOCX member bytes", member_bytes, limits.max_member_bytes)
                    check_limit(
                        "DOCX expanded bytes", expanded_bytes, limits.max_expanded_bytes
                    )
                    outgoing.write(chunk)
            if member_bytes != entry.file_size:
                raise PandocError("DOCX archive has an incorrect member size")
