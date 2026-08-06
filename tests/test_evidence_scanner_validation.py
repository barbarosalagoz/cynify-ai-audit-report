from __future__ import annotations

import zipfile

import pytest

from evidence_scanner.file_validation import FileValidationError, validate_evidence_file


def _write_docx(path, *, macro: bool = False) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
        )
        archive.writestr("_rels/.rels", b"<Relationships></Relationships>")
        archive.writestr("word/document.xml", b"<w:document></w:document>")
        if macro:
            archive.writestr("word/vbaProject.bin", b"macro")


def test_pdf_content_and_declared_type_are_validated(tmp_path):
    path = tmp_path / "evidence.bin"
    path.write_bytes(b"%PDF-1.7\n1 0 obj\nendobj\n%%EOF\n")

    detected = validate_evidence_file(
        path,
        original_name="policy.pdf",
        declared_mime_type="application/pdf",
    )

    assert detected.mime_type == "application/pdf"


def test_renamed_executable_is_rejected(tmp_path):
    path = tmp_path / "evidence.bin"
    path.write_bytes(b"MZ" + b"\x00" * 100 + b"%%EOF")

    with pytest.raises(FileValidationError) as error:
        validate_evidence_file(
            path,
            original_name="invoice.exe.pdf",
            declared_mime_type="application/pdf",
        )

    assert error.value.code == "suspicious_double_extension"


def test_declared_mime_must_match_extension(tmp_path):
    path = tmp_path / "evidence.bin"
    path.write_text("hello", encoding="utf-8")

    with pytest.raises(FileValidationError) as error:
        validate_evidence_file(
            path,
            original_name="notes.txt",
            declared_mime_type="text/csv",
        )

    assert error.value.code == "declared_mime_mismatch"


def test_docx_structure_is_accepted(tmp_path):
    path = tmp_path / "evidence.bin"
    _write_docx(path)

    detected = validate_evidence_file(
        path,
        original_name="policy.docx",
        declared_mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

    assert detected.extension == ".docx"


def test_macro_enabled_ooxml_is_rejected(tmp_path):
    path = tmp_path / "evidence.bin"
    _write_docx(path, macro=True)

    with pytest.raises(FileValidationError) as error:
        validate_evidence_file(
            path,
            original_name="policy.docx",
            declared_mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    assert error.value.code == "macro_enabled_ooxml_not_allowed"
