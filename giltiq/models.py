from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class QualifiedConfirmation:
    """BZSt qualified confirmation (§ 18e UStG) as returned by GET /v1/validate.

    Each ``*_match`` is one of ``match``, ``mismatch``, ``not_queried`` or ``not_provided``.
    """

    name_match: str
    city_match: str
    zip_match: str
    street_match: str
    receipt_id: Optional[str] = None
    issued_at: Optional[str] = None
    content_hash: Optional[str] = None
    source: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> QualifiedConfirmation:
        return cls(
            name_match=data["name_match"],
            city_match=data["city_match"],
            zip_match=data["zip_match"],
            street_match=data["street_match"],
            receipt_id=data.get("receipt_id"),
            issued_at=data.get("issued_at"),
            content_hash=data.get("content_hash"),
            source=data.get("source"),
        )


@dataclass
class ValidationResult:
    valid: Optional[bool]
    vat_id: str
    country_code: str
    vat_number: str
    company_name: Optional[str]
    company_address: Optional[str]
    source: str
    source_timestamp: str
    cache: bool
    qualified_confirmation: Optional[QualifiedConfirmation]
    request_id: str
    requested_at: str

    @classmethod
    def from_dict(cls, data: dict) -> ValidationResult:
        qc = data.get("qualified_confirmation")
        return cls(
            valid=data.get("valid"),
            vat_id=data["vat_id"],
            country_code=data["country_code"],
            vat_number=data["vat_number"],
            company_name=data.get("company_name"),
            company_address=data.get("company_address"),
            source=data["source"],
            source_timestamp=data["source_timestamp"],
            cache=data["cache"],
            qualified_confirmation=QualifiedConfirmation.from_dict(qc) if qc else None,
            request_id=data["request_id"],
            requested_at=data["requested_at"],
        )


@dataclass
class UsageResult:
    plan: str
    period_start: str
    period_end: str
    used: int
    remaining: int
    limit: int

    @classmethod
    def from_dict(cls, data: dict) -> UsageResult:
        return cls(
            plan=data["plan"],
            period_start=data["period"]["start"],
            period_end=data["period"]["end"],
            used=data["requests"]["used"],
            remaining=data["requests"]["remaining"],
            limit=data["requests"]["limit"],
        )


@dataclass
class StatusResult:
    status: str
    vies_status: str
    bzst_status: str
    timestamp: str

    @classmethod
    def from_dict(cls, data: dict) -> StatusResult:
        return cls(
            status=data["status"],
            vies_status=data["sources"]["vies"]["status"],
            bzst_status=data["sources"]["bzst"]["status"],
            timestamp=data["timestamp"],
        )


@dataclass
class ValidateOptions:
    # Your own German VAT ID (DE + 9 digits). Required for qualified confirmations
    # (§ 18e UStG): a missing or non-German value returns 400 INVALID_REQUESTER_VAT_ID.
    requester_vat_id: Optional[str] = None
    company_name: Optional[str] = None
    company_city: Optional[str] = None
    company_zip: Optional[str] = None
    company_street: Optional[str] = None
    # Your own label stored on the receipt, e.g. an invoice number (max 128 chars).
    reference: Optional[str] = None
    force_live: bool = False


@dataclass
class ClaimStatusResult:
    status: str  # "claimed" | "unclaimed"
    email_verified: bool

    @classmethod
    def from_dict(cls, data: dict) -> ClaimStatusResult:
        return cls(status=data["status"], email_verified=bool(data["email_verified"]))


@dataclass
class ClaimResult:
    # Short-lived (1h) link a human opens to enter and verify an email.
    claim_url: str
    expires_at: str
    # True whenever an email was supplied; does not reveal whether the address already has an account.
    verification_sent: bool

    @classmethod
    def from_dict(cls, data: dict) -> ClaimResult:
        return cls(
            claim_url=data["claim_url"],
            expires_at=data["expires_at"],
            verification_sent=bool(data["verification_sent"]),
        )


@dataclass
class Receipt:
    """A stored qualified confirmation receipt (GET /v1/qualified-confirmations/{receipt_id})."""

    receipt_id: str
    receipt_version: int  # 0 = issued before checksums existed, 1 = hashed
    reference: Optional[str]
    target_vat_id: str
    requester_vat_id: Optional[str]
    input: dict
    result: dict
    bzst_request_id: Optional[str]
    issued_at: str
    content_hash: Optional[str]
    source: str

    @classmethod
    def from_dict(cls, data: dict) -> Receipt:
        return cls(
            receipt_id=data["receipt_id"],
            receipt_version=data["receipt_version"],
            reference=data.get("reference"),
            target_vat_id=data["target_vat_id"],
            requester_vat_id=data.get("requester_vat_id"),
            input=data["input"],
            result=data["result"],
            bzst_request_id=data.get("bzst_request_id"),
            issued_at=data["issued_at"],
            content_hash=data.get("content_hash"),
            source=data["source"],
        )


@dataclass
class ReceiptList:
    items: list[Receipt]
    next_cursor: Optional[str]  # None when there are no more pages

    @classmethod
    def from_dict(cls, data: dict) -> ReceiptList:
        return cls(
            items=[Receipt.from_dict(i) for i in data["items"]],
            next_cursor=data.get("next_cursor"),
        )


@dataclass
class ReceiptVerification:
    receipt_id: str
    receipt_version: int
    issued_at: str
    content_hash: Optional[str]
    integrity: str  # "verified" | "mismatch" | "unhashed"
    # Present only when a content hash was supplied to verify against.
    matches_supplied_hash: Optional[bool] = None

    @classmethod
    def from_dict(cls, data: dict) -> ReceiptVerification:
        return cls(
            receipt_id=data["receipt_id"],
            receipt_version=data["receipt_version"],
            issued_at=data["issued_at"],
            content_hash=data.get("content_hash"),
            integrity=data["integrity"],
            matches_supplied_hash=data.get("matches_supplied_hash"),
        )
