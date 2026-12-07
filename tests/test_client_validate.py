import httpx
import respx

from giltiq import Giltiq
from giltiq.models import ValidateOptions

RESPONSE = {
    "valid": True,
    "vat_id": "DE811575812",
    "country_code": "DE",
    "vat_number": "811575812",
    "company_name": None,
    "company_address": None,
    "source": "bzst",
    "source_timestamp": "2026-12-07T10:00:00.000Z",
    "cache": False,
    "qualified_confirmation": None,
    "request_id": "req_1",
    "requested_at": "2026-12-07T10:00:00.000Z",
}


@respx.mock
def test_validate_sends_company_street_and_reference():
    route = respx.get("https://api.giltiq.de/v1/validate/DE811575812").mock(
        return_value=httpx.Response(200, json=RESPONSE)
    )
    client = Giltiq(api_key="k")
    client.validate(
        "DE811575812",
        ValidateOptions(
            requester_vat_id="DE123456789",
            company_street="An der Küppe 1",
            reference="RE-2026-0042",
        ),
    )
    params = route.calls.last.request.url.params
    assert params["company_street"] == "An der Küppe 1"
    assert params["reference"] == "RE-2026-0042"
    assert params["requester_vat_id"] == "DE123456789"


@respx.mock
def test_validate_omits_unset_street_and_reference():
    route = respx.get("https://api.giltiq.de/v1/validate/DE811575812").mock(
        return_value=httpx.Response(200, json=RESPONSE)
    )
    Giltiq(api_key="k").validate("DE811575812")
    params = route.calls.last.request.url.params
    assert "company_street" not in params
    assert "reference" not in params
