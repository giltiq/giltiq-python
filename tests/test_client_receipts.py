import httpx
import pytest
import respx

from giltiq import AsyncGiltiq, Giltiq, GiltiqApiError

ID = "GQ-QC-20260410-A7K2M9P4R3"
BASE = "https://api.giltiq.de/v1/qualified-confirmations"
RECEIPT = {
    "receipt_id": ID,
    "receipt_version": 1,
    "reference": "RE-1",
    "target_vat_id": "DE811575812",
    "requester_vat_id": "DE123456789",
    "input": {"company_name": None, "company_street": None, "company_zip": None, "company_city": None},
    "result": {"valid": True, "name_match": "match"},
    "bzst_request_id": "B1",
    "issued_at": "2026-04-10T12:34:56.000Z",
    "content_hash": "a" * 64,
    "source": "giltiq-issued",
}


@respx.mock
def test_get_receipt():
    route = respx.get(f"{BASE}/{ID}").mock(return_value=httpx.Response(200, json=RECEIPT))
    r = Giltiq(api_key="k").get_qualified_confirmation(ID)
    assert r.receipt_id == ID and r.reference == "RE-1"
    assert route.calls.last.request.headers["X-API-Key"] == "k"


@respx.mock
def test_get_receipt_404():
    respx.get(f"{BASE}/nope").mock(
        return_value=httpx.Response(404, json={"error": {"code": "NOT_FOUND", "message": "Receipt not found"}})
    )
    with pytest.raises(GiltiqApiError) as e:
        Giltiq(api_key="k").get_qualified_confirmation("nope")
    assert e.value.status == 404 and e.value.code == "NOT_FOUND"


@respx.mock
def test_list_receipts_params_and_cursor():
    route = respx.get(BASE).mock(return_value=httpx.Response(200, json={"items": [RECEIPT], "next_cursor": "c2"}))
    page = Giltiq(api_key="k").list_qualified_confirmations(
        reference="RE-1", target_vat_id="DE811575812", limit=5, cursor="c1"
    )
    p = route.calls.last.request.url.params
    assert (p["reference"], p["target_vat_id"], p["limit"], p["cursor"]) == ("RE-1", "DE811575812", "5", "c1")
    assert page.next_cursor == "c2" and page.items[0].receipt_id == ID


@respx.mock
def test_list_receipts_no_params():
    route = respx.get(BASE).mock(return_value=httpx.Response(200, json={"items": [], "next_cursor": None}))
    page = Giltiq(api_key="k").list_qualified_confirmations()
    assert dict(route.calls.last.request.url.params) == {} and page.next_cursor is None


@respx.mock
def test_verify_with_and_without_hash():
    body = {"receipt_id": ID, "receipt_version": 1, "issued_at": "t", "content_hash": "a" * 64,
            "integrity": "verified", "matches_supplied_hash": True}
    route = respx.get(f"{BASE}/{ID}/verify").mock(return_value=httpx.Response(200, json=body))
    c = Giltiq(api_key="k")
    v = c.verify_qualified_confirmation(ID, "a" * 64)
    assert v.integrity == "verified" and v.matches_supplied_hash is True
    assert route.calls.last.request.url.params["content_hash"] == "a" * 64
    c.verify_qualified_confirmation(ID)
    assert "content_hash" not in route.calls.last.request.url.params


@respx.mock
def test_download_pdf_returns_bytes_and_rejects_bad_format():
    route = respx.get(f"{BASE}/{ID}").mock(return_value=httpx.Response(200, content=b"%PDF-1.4"))
    c = Giltiq(api_key="k")
    assert c.download_qualified_confirmation(ID, "pdf") == b"%PDF-1.4"
    assert route.calls.last.request.url.params["format"] == "pdf"
    with pytest.raises(ValueError):
        c.download_qualified_confirmation(ID, "docx")


@respx.mock
@pytest.mark.asyncio
async def test_async_get_list_verify_download():
    respx.get(f"{BASE}/{ID}", params={"format": "html"}).mock(return_value=httpx.Response(200, content=b"<html>"))
    respx.get(f"{BASE}/{ID}/verify").mock(
        return_value=httpx.Response(200, json={"receipt_id": ID, "receipt_version": 0, "issued_at": "t",
                                               "content_hash": None, "integrity": "unhashed"}))
    respx.get(BASE).mock(return_value=httpx.Response(200, json={"items": [RECEIPT], "next_cursor": None}))
    respx.get(f"{BASE}/{ID}").mock(return_value=httpx.Response(200, json=RECEIPT))
    c = AsyncGiltiq(api_key="k")
    assert (await c.get_qualified_confirmation(ID)).receipt_id == ID
    assert len((await c.list_qualified_confirmations()).items) == 1
    assert (await c.verify_qualified_confirmation(ID)).integrity == "unhashed"
    assert await c.download_qualified_confirmation(ID, "html") == b"<html>"
    await c.close()
