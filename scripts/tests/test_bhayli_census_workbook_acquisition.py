from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from acquire_bhayli_census_workbook import (  # noqa: E402
    EXPECTED_FILENAME,
    AcquisitionError,
    acquire_workbook,
)


class FakeResponse(io.BytesIO):
    status = 200

    def __init__(self, content: bytes, *, url: str = "https://censusindia.mha.gov.in/resource.xlsx"):
        super().__init__(content)
        self.headers = {"Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()

    def geturl(self):
        return self.url


def minimal_xlsx() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<workbook/>")
    return buffer.getvalue()


def destination(tmp_path: Path) -> Path:
    return tmp_path / EXPECTED_FILENAME


def test_acquires_valid_xlsx_and_writes_hash_provenance(tmp_path):
    payload = minimal_xlsx()
    result = acquire_workbook(destination(tmp_path), opener=lambda *_a, **_k: FakeResponse(payload))
    path = destination(tmp_path)
    assert path.read_bytes() == payload
    assert result["bytes"] == len(payload)
    assert len(result["sha256"]) == 64
    assert result["validation"] == "xlsx_zip_integrity_passed"
    assert path.with_suffix(path.suffix + ".provenance.json").is_file()
    assert "No population values" in result["limitations"][1]


def test_refuses_to_overwrite_existing_workbook(tmp_path):
    path = destination(tmp_path)
    path.write_bytes(b"keep")
    with pytest.raises(AcquisitionError, match="overwrite"):
        acquire_workbook(path, opener=lambda *_a, **_k: FakeResponse(minimal_xlsx()))
    assert path.read_bytes() == b"keep"


def test_rejects_html_error_page(tmp_path):
    with pytest.raises(AcquisitionError, match="not an XLSX"):
        acquire_workbook(destination(tmp_path), opener=lambda *_a, **_k: FakeResponse(b"<html>not found</html>"))


def test_rejects_redirect_to_untrusted_host(tmp_path):
    response = FakeResponse(minimal_xlsx(), url="https://example.com/fake.xlsx")
    with pytest.raises(AcquisitionError, match="redirect"):
        acquire_workbook(destination(tmp_path), opener=lambda *_a, **_k: response)


def test_rejects_non_official_source_url(tmp_path):
    with pytest.raises(AcquisitionError, match="official Census"):
        acquire_workbook(destination(tmp_path), source_url="http://example.com/file.xlsx")
