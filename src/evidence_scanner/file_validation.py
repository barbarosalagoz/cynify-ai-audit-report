"""Content-based validation for Cynify's deliberately narrow evidence allowlist.

This module never trusts the browser-declared MIME type or filename extension
alone. It identifies supported formats from signatures/structure, rejects
macro-enabled or embedded-object OOXML documents, and never extracts archives.
"""
from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


MAX_OOXML_ENTRIES = 10_000
MAX_OOXML_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_OOXML_MEMBER_BYTES = 100 * 1024 * 1024
MAX_OOXML_COMPRESSION_RATIO = 200

_ALLOWED_MIME_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

_DANGEROUS_SUFFIXES = {
    ".exe",
    ".dll",
    ".com",
    ".scr",
    ".bat",
    ".cmd",
    ".ps1",
    ".js",
    ".jse",
    ".vbs",
    ".vbe",
    ".jar",
    ".msi",
    ".hta",
    ".lnk",
    ".iso",
    ".img",
    ".rar",
    ".7z",
    ".zip",
}

_DANGEROUS_OOXML_MEMBER_SUFFIXES = (
    ".exe",
    ".dll",
    ".com",
    ".scr",
    ".bat",
    ".cmd",
    ".ps1",
    ".js",
    ".jse",
    ".vbs",
    ".vbe",
    ".jar",
    ".msi",
    ".hta",
    ".lnk",
)


class FileValidationError(ValueError):
    def __init__(self, code: str, detected_mime_type: str | None = None):
        super().__init__(code)
        self.code = code
        self.detected_mime_type = detected_mime_type


@dataclass(frozen=True)
class DetectedFile:
    extension: str
    mime_type: str


def _safe_basename(original_name: str) -> str:
    if not original_name or "\x00" in original_name:
        raise FileValidationError("invalid_original_name")
    basename = PurePosixPath(original_name.replace("\\", "/")).name
    if basename in {"", ".", ".."}:
        raise FileValidationError("invalid_original_name")
    return basename


def _extension_and_expected_mime(original_name: str) -> tuple[str, str]:
    basename = _safe_basename(original_name)
    suffixes = [suffix.lower() for suffix in PurePosixPath(basename).suffixes]
    if not suffixes:
        raise FileValidationError("missing_file_extension")
    extension = suffixes[-1]
    expected_mime = _ALLOWED_MIME_BY_EXTENSION.get(extension)
    if expected_mime is None:
        raise FileValidationError("unsupported_file_extension")
    if any(suffix in _DANGEROUS_SUFFIXES for suffix in suffixes[:-1]):
        raise FileValidationError("suspicious_double_extension")
    return extension, expected_mime


def _normalized_mime(value: str) -> str:
    return value.split(";", 1)[0].strip().lower()


def _validate_pdf(path: Path) -> None:
    with path.open("rb") as stream:
        head = stream.read(8)
        if not head.startswith(b"%PDF-"):
            raise FileValidationError("invalid_pdf_signature", "application/pdf")
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(max(0, size - 4096))
        tail = stream.read()
    if b"%%EOF" not in tail:
        raise FileValidationError("invalid_pdf_structure", "application/pdf")


def _validate_png(path: Path) -> None:
    data = path.read_bytes()
    if len(data) < 33 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise FileValidationError("invalid_png_signature", "image/png")
    if data[12:16] != b"IHDR" or b"IEND\xaeB`\x82" not in data[-64:]:
        raise FileValidationError("invalid_png_structure", "image/png")


def _validate_jpeg(path: Path) -> None:
    with path.open("rb") as stream:
        head = stream.read(3)
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(max(0, size - 2))
        tail = stream.read()
    if head != b"\xff\xd8\xff" or tail != b"\xff\xd9":
        raise FileValidationError("invalid_jpeg_structure", "image/jpeg")


def _validate_text(path: Path, csv_expected: bool) -> None:
    data = path.read_bytes()
    if b"\x00" in data:
        raise FileValidationError("binary_content_in_text_file")
    if any(byte < 32 and byte not in (9, 10, 13) for byte in data):
        raise FileValidationError("control_character_in_text_file")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise FileValidationError("text_is_not_utf8") from exc
    if csv_expected:
        try:
            rows = csv.reader(io.StringIO(text, newline=""))
            first_row = next(rows, None)
            if first_row is None:
                raise FileValidationError("empty_csv_file", "text/csv")
            if len(first_row) > 10_000:
                raise FileValidationError("csv_column_limit_exceeded", "text/csv")
            for index, row in enumerate(rows, start=2):
                if index > 1_000_000:
                    raise FileValidationError("csv_row_limit_exceeded", "text/csv")
                if len(row) > 10_000:
                    raise FileValidationError("csv_column_limit_exceeded", "text/csv")
        except csv.Error as exc:
            raise FileValidationError("invalid_csv_structure", "text/csv") from exc


def _normalized_zip_name(name: str) -> str:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    if path.is_absolute() or any(part == ".." for part in path.parts):
        raise FileValidationError("ooxml_path_traversal")
    return normalized


def _validate_ooxml(path: Path, extension: str) -> None:
    mime = _ALLOWED_MIME_BY_EXTENSION[extension]
    if not zipfile.is_zipfile(path):
        raise FileValidationError("invalid_ooxml_container", mime)

    required_member = "word/document.xml" if extension == ".docx" else "xl/workbook.xml"
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if not 1 <= len(infos) <= MAX_OOXML_ENTRIES:
            raise FileValidationError("ooxml_entry_limit_exceeded", mime)

        names: set[str] = set()
        total_uncompressed = 0
        total_compressed = 0
        for info in infos:
            name = _normalized_zip_name(info.filename)
            lower_name = name.lower()
            names.add(name)
            if info.flag_bits & 0x1:
                raise FileValidationError("encrypted_ooxml_not_allowed", mime)
            if info.file_size > MAX_OOXML_MEMBER_BYTES:
                raise FileValidationError("ooxml_member_size_limit_exceeded", mime)
            total_uncompressed += info.file_size
            total_compressed += info.compress_size
            if total_uncompressed > MAX_OOXML_UNCOMPRESSED_BYTES:
                raise FileValidationError("ooxml_uncompressed_size_limit_exceeded", mime)
            if "vbaproject.bin" in lower_name:
                raise FileValidationError("macro_enabled_ooxml_not_allowed", mime)
            if lower_name.startswith(("word/embeddings/", "xl/embeddings/")):
                raise FileValidationError("embedded_object_not_allowed", mime)
            if lower_name.endswith(_DANGEROUS_OOXML_MEMBER_SUFFIXES):
                raise FileValidationError("executable_in_ooxml_not_allowed", mime)

        if total_uncompressed and total_compressed == 0:
            raise FileValidationError("invalid_ooxml_compression", mime)
        if total_compressed and total_uncompressed / total_compressed > MAX_OOXML_COMPRESSION_RATIO:
            raise FileValidationError("ooxml_compression_ratio_exceeded", mime)

        required = {"[Content_Types].xml", "_rels/.rels", required_member}
        if not required.issubset(names):
            raise FileValidationError("invalid_ooxml_structure", mime)

        content_type_info = archive.getinfo("[Content_Types].xml")
        if content_type_info.file_size > 2 * 1024 * 1024:
            raise FileValidationError("invalid_ooxml_content_types", mime)
        content_types = archive.read(content_type_info)
        if b"<Types" not in content_types:
            raise FileValidationError("invalid_ooxml_content_types", mime)


def validate_evidence_file(
    path: str | Path,
    *,
    original_name: str,
    declared_mime_type: str,
) -> DetectedFile:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileValidationError("downloaded_file_missing")

    extension, expected_mime = _extension_and_expected_mime(original_name)
    if _normalized_mime(declared_mime_type) != expected_mime:
        raise FileValidationError("declared_mime_mismatch", expected_mime)

    if extension == ".pdf":
        _validate_pdf(file_path)
    elif extension == ".png":
        _validate_png(file_path)
    elif extension in {".jpg", ".jpeg"}:
        _validate_jpeg(file_path)
    elif extension == ".txt":
        _validate_text(file_path, csv_expected=False)
    elif extension == ".csv":
        _validate_text(file_path, csv_expected=True)
    elif extension in {".docx", ".xlsx"}:
        _validate_ooxml(file_path, extension)
    else:  # Defensive: the allowlist lookup above should make this unreachable.
        raise FileValidationError("unsupported_file_extension")

    return DetectedFile(extension=extension, mime_type=expected_mime)
