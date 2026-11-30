from giltiq.models import ValidationResult

BASE = {
    "valid": True,
    "vat_id": "DE811575812",
    "country_code": "DE",
    "vat_number": "811575812",
    "company_name": "Bundeszentralamt für Steuern",
    "company_address": "An der Küppe 1, 53225 Bonn",
    "source": "bzst",
    "source_timestamp": "2026-03-25T10:00:00.000Z",
    "cache": False,
    "request_id": "req_1",
    "requested_at": "2026-03-25T10:00:00.000Z",
}

QC = {
    "name_match": "match",
    "city_match": "match",
    "zip_match": "mismatch",
    "street_match": "not_queried",
    "receipt_id": "GQ-QC-20260325-X1Y2Z3A4B5",
    "issued_at": "2026-03-25T10:00:00.000Z",
    "content_hash": "3f7a9c1e",
    "source": "giltiq-issued",
}


def test_qualified_confirmation_parses_api_shape():
    r = ValidationResult.from_dict({**BASE, "qualified_confirmation": QC})
    qc = r.qualified_confirmation
    assert qc is not None
    assert qc.name_match == "match"
    assert qc.zip_match == "mismatch"
    assert qc.street_match == "not_queried"
    assert qc.receipt_id == "GQ-QC-20260325-X1Y2Z3A4B5"
    assert qc.content_hash == "3f7a9c1e"
    assert qc.source == "giltiq-issued"


def test_qualified_confirmation_null():
    r = ValidationResult.from_dict({**BASE, "qualified_confirmation": None})
    assert r.qualified_confirmation is None


def test_qualified_confirmation_tolerates_missing_and_unknown_fields():
    # Older receipts have no content_hash; the API may add fields later.
    partial = {k: v for k, v in QC.items() if k != "content_hash"}
    partial["future_field"] = "x"
    r = ValidationResult.from_dict({**BASE, "qualified_confirmation": partial})
    assert r.qualified_confirmation is not None
    assert r.qualified_confirmation.content_hash is None
