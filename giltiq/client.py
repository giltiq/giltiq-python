from __future__ import annotations

import time
from typing import Any, Optional
from urllib.parse import quote

import httpx

from .models import (
    ClaimResult,
    ClaimStatusResult,
    Receipt,
    ReceiptList,
    ReceiptVerification,
    StatusResult,
    UsageResult,
    ValidateOptions,
    ValidationResult,
)


class GiltiqApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        request_id: Optional[str] = None,
        limit: Optional[int] = None,
        used: Optional[int] = None,
        upgrade_url: Optional[str] = None,
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.request_id = request_id
        # Set for QUALIFIED_QUOTA_EXCEEDED (402): monthly allowance, used so far, upgrade link.
        self.limit = limit
        self.used = used
        self.upgrade_url = upgrade_url


class Giltiq:
    """Synchronous Giltiq API client."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.giltiq.de",
        timeout: float = 15.0,
        retries: int = 2,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"X-API-Key": self.api_key},
            timeout=self.timeout,
        )

    def validate(self, vat_id: str, options: Optional[ValidateOptions] = None) -> ValidationResult:
        params: dict[str, str] = {}
        if options:
            if options.requester_vat_id:
                params["requester_vat_id"] = options.requester_vat_id
            if options.company_name:
                params["company_name"] = options.company_name
            if options.company_city:
                params["company_city"] = options.company_city
            if options.company_zip:
                params["company_zip"] = options.company_zip
            if options.company_street:
                params["company_street"] = options.company_street
            if options.reference:
                params["reference"] = options.reference
            if options.force_live:
                params["force_live"] = "true"

        data = self._request("GET", f"/v1/validate/{quote(vat_id)}", params=params)
        return ValidationResult.from_dict(data)

    def usage(self) -> UsageResult:
        data = self._request("GET", "/v1/usage")
        return UsageResult.from_dict(data)

    def status(self) -> StatusResult:
        data = self._request("GET", "/v1/status")
        return StatusResult.from_dict(data)

    def claim_status(self) -> ClaimStatusResult:
        """Whether this account already has a verified email (GET /v1/account/claim)."""
        return ClaimStatusResult.from_dict(self._request("GET", "/v1/account/claim"))

    def claim(self, email: Optional[str] = None, lang: Optional[str] = None) -> ClaimResult:
        """Start the claim flow (POST /v1/account/claim) for an account created without an email.

        Required before checkout. Without ``email`` you get a ``claim_url`` to hand to a human;
        with it the verification mail is sent now. Raises GiltiqApiError ALREADY_CLAIMED (409)
        if the account already has a verified email; 429 after 3 starts per hour.
        """
        body: dict[str, str] = {}
        if email:
            body["email"] = email
        if lang:
            body["lang"] = lang
        return ClaimResult.from_dict(self._request("POST", "/v1/account/claim", json=body))

    def get_qualified_confirmation(self, receipt_id: str) -> Receipt:
        """Retrieve a stored receipt (GET /v1/qualified-confirmations/{receipt_id})."""
        data = self._request("GET", f"/v1/qualified-confirmations/{quote(receipt_id, safe='')}")
        return Receipt.from_dict(data)

    def list_qualified_confirmations(
        self,
        reference: Optional[str] = None,
        target_vat_id: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> ReceiptList:
        """List receipts, newest first (GET /v1/qualified-confirmations). Pass ``next_cursor`` as ``cursor`` for the next page."""
        params: dict[str, str] = {}
        if reference:
            params["reference"] = reference
        if target_vat_id:
            params["target_vat_id"] = target_vat_id
        if limit is not None:
            params["limit"] = str(limit)
        if cursor:
            params["cursor"] = cursor
        data = self._request("GET", "/v1/qualified-confirmations", params=params)
        return ReceiptList.from_dict(data)

    def verify_qualified_confirmation(
        self, receipt_id: str, content_hash: Optional[str] = None
    ) -> ReceiptVerification:
        """Check that a receipt is unaltered (public endpoint). Pass the 64-hex hash printed on the receipt to also confirm it matches."""
        params = {"content_hash": content_hash} if content_hash else {}
        data = self._request(
            "GET", f"/v1/qualified-confirmations/{quote(receipt_id, safe='')}/verify", params=params
        )
        return ReceiptVerification.from_dict(data)

    def download_qualified_confirmation(self, receipt_id: str, format: str) -> bytes:
        """Download a receipt as ``"html"`` or ``"pdf"`` (GET /v1/qualified-confirmations/{receipt_id}?format=...)."""
        if format not in ("html", "pdf"):
            raise ValueError("format must be 'html' or 'pdf'")
        return self._request(
            "GET",
            f"/v1/qualified-confirmations/{quote(receipt_id, safe='')}",
            params={"format": format},
            raw=True,
        )

    def _request(self, method: str, path: str, raw: bool = False, **kwargs: Any) -> Any:
        for attempt in range(self.retries + 1):
            try:
                response = self._client.request(method, path, **kwargs)
                if response.status_code >= 500 and attempt < self.retries:
                    time.sleep(min(1 * 2**attempt, 10))
                    continue
                if not response.is_success:
                    error = response.json().get("error", {})
                    raise GiltiqApiError(
                        response.status_code,
                        error.get("code", "UNKNOWN"),
                        error.get("message", response.reason_phrase or "Unknown error"),
                        error.get("request_id"),
                        error.get("limit"),
                        error.get("used"),
                        error.get("upgrade_url"),
                    )
                return response.content if raw else response.json()
            except httpx.TimeoutException:
                if attempt < self.retries:
                    continue
                raise GiltiqApiError(0, "TIMEOUT", "Request timed out")
        raise GiltiqApiError(0, "UNKNOWN", "Request failed after retries")

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Giltiq:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()


class AsyncGiltiq:
    """Asynchronous Giltiq API client."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.giltiq.de",
        timeout: float = 15.0,
        retries: int = 2,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"X-API-Key": self.api_key},
            timeout=self.timeout,
        )

    async def validate(self, vat_id: str, options: Optional[ValidateOptions] = None) -> ValidationResult:
        params: dict[str, str] = {}
        if options:
            if options.requester_vat_id:
                params["requester_vat_id"] = options.requester_vat_id
            if options.company_name:
                params["company_name"] = options.company_name
            if options.company_city:
                params["company_city"] = options.company_city
            if options.company_zip:
                params["company_zip"] = options.company_zip
            if options.company_street:
                params["company_street"] = options.company_street
            if options.reference:
                params["reference"] = options.reference
            if options.force_live:
                params["force_live"] = "true"

        data = await self._request("GET", f"/v1/validate/{quote(vat_id)}", params=params)
        return ValidationResult.from_dict(data)

    async def usage(self) -> UsageResult:
        data = await self._request("GET", "/v1/usage")
        return UsageResult.from_dict(data)

    async def status(self) -> StatusResult:
        data = await self._request("GET", "/v1/status")
        return StatusResult.from_dict(data)

    async def claim_status(self) -> ClaimStatusResult:
        """Whether this account already has a verified email (GET /v1/account/claim)."""
        return ClaimStatusResult.from_dict(await self._request("GET", "/v1/account/claim"))

    async def claim(self, email: Optional[str] = None, lang: Optional[str] = None) -> ClaimResult:
        """Start the claim flow (POST /v1/account/claim) for an account created without an email.

        Required before checkout. Without ``email`` you get a ``claim_url`` to hand to a human;
        with it the verification mail is sent now. Raises GiltiqApiError ALREADY_CLAIMED (409)
        if the account already has a verified email; 429 after 3 starts per hour.
        """
        body: dict[str, str] = {}
        if email:
            body["email"] = email
        if lang:
            body["lang"] = lang
        return ClaimResult.from_dict(await self._request("POST", "/v1/account/claim", json=body))

    async def get_qualified_confirmation(self, receipt_id: str) -> Receipt:
        """Retrieve a stored receipt (GET /v1/qualified-confirmations/{receipt_id})."""
        data = await self._request("GET", f"/v1/qualified-confirmations/{quote(receipt_id, safe='')}")
        return Receipt.from_dict(data)

    async def list_qualified_confirmations(
        self,
        reference: Optional[str] = None,
        target_vat_id: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> ReceiptList:
        """List receipts, newest first (GET /v1/qualified-confirmations). Pass ``next_cursor`` as ``cursor`` for the next page."""
        params: dict[str, str] = {}
        if reference:
            params["reference"] = reference
        if target_vat_id:
            params["target_vat_id"] = target_vat_id
        if limit is not None:
            params["limit"] = str(limit)
        if cursor:
            params["cursor"] = cursor
        data = await self._request("GET", "/v1/qualified-confirmations", params=params)
        return ReceiptList.from_dict(data)

    async def verify_qualified_confirmation(
        self, receipt_id: str, content_hash: Optional[str] = None
    ) -> ReceiptVerification:
        """Check that a receipt is unaltered (public endpoint). Pass the 64-hex hash printed on the receipt to also confirm it matches."""
        params = {"content_hash": content_hash} if content_hash else {}
        data = await self._request(
            "GET", f"/v1/qualified-confirmations/{quote(receipt_id, safe='')}/verify", params=params
        )
        return ReceiptVerification.from_dict(data)

    async def download_qualified_confirmation(self, receipt_id: str, format: str) -> bytes:
        """Download a receipt as ``"html"`` or ``"pdf"`` (GET /v1/qualified-confirmations/{receipt_id}?format=...)."""
        if format not in ("html", "pdf"):
            raise ValueError("format must be 'html' or 'pdf'")
        return await self._request(
            "GET",
            f"/v1/qualified-confirmations/{quote(receipt_id, safe='')}",
            params={"format": format},
            raw=True,
        )

    async def _request(self, method: str, path: str, raw: bool = False, **kwargs: Any) -> Any:
        import asyncio

        for attempt in range(self.retries + 1):
            try:
                response = await self._client.request(method, path, **kwargs)
                if response.status_code >= 500 and attempt < self.retries:
                    await asyncio.sleep(min(1 * 2**attempt, 10))
                    continue
                if not response.is_success:
                    error = response.json().get("error", {})
                    raise GiltiqApiError(
                        response.status_code,
                        error.get("code", "UNKNOWN"),
                        error.get("message", response.reason_phrase or "Unknown error"),
                        error.get("request_id"),
                        error.get("limit"),
                        error.get("used"),
                        error.get("upgrade_url"),
                    )
                return response.content if raw else response.json()
            except httpx.TimeoutException:
                if attempt < self.retries:
                    continue
                raise GiltiqApiError(0, "TIMEOUT", "Request timed out")
        raise GiltiqApiError(0, "UNKNOWN", "Request failed after retries")

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> AsyncGiltiq:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
