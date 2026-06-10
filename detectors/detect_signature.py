"""
Detector 6 — Digital signature validation using pyHanko.

Validates embedded PDF digital signatures:
- intactness (signature math)
- trustworthiness (cert chain, ignored here — empty ValidationContext)
- timestamp presence/validity
- modifications made AFTER signing (incremental updates outside signed byte range)

Vietnamese banking PDFs (UNC, sao kê, hoá đơn) usually have NO embedded signature —
that's the normal case and we return an empty list. We only flag when something is
actively wrong, or as a positive signal when a valid signature IS present.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Literal, TypedDict

logger = logging.getLogger(__name__)

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


DETECTOR_NAME = "detect_signature"

# Producer/Creator substrings that hint a signature workflow was involved.
# If we see these but find zero signatures, emit an informational LOW flag.
_SIGNATURE_PRODUCER_HINTS = (
    "adobe sign",
    "docusign",
    "signnow",
    "hellosign",
    "viettel-ca",
    "viettelca",
    "vnpt-ca",
    "vnptca",
    "fpt-ca",
    "fptca",
    "misa esign",
    "esign",
    "ca2",
    "signing",
    "signed by",
)


def _make_flag(
    flag_id: str,
    severity: Severity,
    message: str,
    evidence: dict[str, Any],
) -> Flag:
    return Flag(
        id=flag_id,
        severity=severity,
        detector=DETECTOR_NAME,
        message=message,
        evidence=evidence,
    )


def _producer_suggests_signature(pdf_path: Path) -> tuple[bool, str]:
    """
    Quick metadata peek to see if Producer/Creator imply a signing workflow.
    Uses pymupdf because it's the lightest reader we have available.
    Returns (suggests_signed, hint_string).
    """
    try:
        import fitz  # pymupdf

        with fitz.open(pdf_path) as doc:
            meta = doc.metadata or {}
            haystack = " ".join(
                str(meta.get(k, "") or "") for k in ("producer", "creator", "title", "subject", "keywords")
            ).lower()
            for hint in _SIGNATURE_PRODUCER_HINTS:
                if hint in haystack:
                    return True, hint
    except Exception as exc:  # noqa: BLE001
        logger.debug("producer hint probe failed: %s", exc)
    return False, ""


def _summarize_signer(sig: Any) -> dict[str, Any]:
    """Pull a small, JSON-safe summary out of an EmbeddedPdfSignature."""
    info: dict[str, Any] = {}
    try:
        info["field_name"] = getattr(sig, "field_name", None)
    except Exception:  # noqa: BLE001
        pass
    try:
        info["sig_object_type"] = str(getattr(sig, "sig_object_type", "") or "")
    except Exception:  # noqa: BLE001
        pass
    try:
        signer_cert = getattr(sig, "signer_cert", None)
        if signer_cert is not None:
            subject = getattr(signer_cert, "subject", None)
            if subject is not None:
                info["signer_subject"] = subject.human_friendly
    except Exception:  # noqa: BLE001
        pass
    try:
        signed_dt = getattr(sig, "self_reported_timestamp", None)
        if signed_dt is not None:
            info["self_reported_timestamp"] = str(signed_dt)
    except Exception:  # noqa: BLE001
        pass
    try:
        signed_ranges = getattr(sig, "signed_byte_range", None) or getattr(sig, "byte_range", None)
        if signed_ranges is not None:
            info["signed_byte_range"] = list(signed_ranges)
    except Exception:  # noqa: BLE001
        pass
    return info


def _detect_modifications_after_signing(reader: Any, sig: Any) -> tuple[bool, dict[str, Any]]:
    """
    Best-effort detection of "changes after signing".
    pyHanko exposes a few different APIs across versions — we probe each
    defensively and fall back to comparing signed byte range vs total file size.
    """
    evidence: dict[str, Any] = {}

    # 1) Newest pyHanko: EmbeddedPdfSignature.diff_result / modification_level
    for attr in ("modification_level", "diff_result", "coverage"):
        try:
            val = getattr(sig, attr, None)
            if val is not None:
                evidence[attr] = str(val)
        except Exception:  # noqa: BLE001
            pass

    mod_level_str = evidence.get("modification_level", "").lower()
    coverage_str = evidence.get("coverage", "").lower()

    # ModificationLevel.NONE / LTA_UPDATES are benign; FORM_FILLING/ANNOTATIONS
    # are debatable; OTHER is bad.
    if "other" in mod_level_str or "unsafe" in coverage_str:
        return True, evidence
    if "form_filling" in mod_level_str or "annotations" in mod_level_str:
        evidence["note"] = "post-signing form/annotation changes (possibly benign)"
        return True, evidence

    # 2) Fallback: signed byte range vs file size
    try:
        signed_ranges = getattr(sig, "signed_byte_range", None) or getattr(sig, "byte_range", None)
        total_len = getattr(reader, "stream", None)
        if signed_ranges is not None and total_len is not None:
            stream = reader.stream
            stream.seek(0, 2)
            file_size = stream.tell()
            # byte_range is [offset1, len1, offset2, len2]; signature gap sits between them
            if len(signed_ranges) >= 4:
                covered_end = signed_ranges[2] + signed_ranges[3]
                evidence["file_size"] = file_size
                evidence["covered_end"] = covered_end
                # Tolerate a tiny tail (whitespace/EOF marker)
                if file_size - covered_end > 1024:
                    evidence["uncovered_tail_bytes"] = file_size - covered_end
                    return True, evidence
    except Exception as exc:  # noqa: BLE001
        logger.debug("byte-range fallback failed: %s", exc)

    return False, evidence


def detect(pdf_path: Path) -> list[Flag]:
    """
    Entry point. NEVER raises — returns [] on any failure.
    """
    flags: list[Flag] = []

    try:
        # Import inside detect() so a missing pyHanko doesn't kill the whole pipeline.
        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import validate_pdf_signature
        from pyhanko_certvalidator import ValidationContext
    except Exception as exc:  # noqa: BLE001
        logger.warning("pyHanko unavailable, skipping signature detector: %s", exc)
        return flags

    try:
        with open(pdf_path, "rb") as fh:
            try:
                reader = PdfFileReader(fh, strict=False)
            except Exception as exc:  # noqa: BLE001
                logger.info("PdfFileReader failed to open %s: %s", pdf_path, exc)
                return flags

            try:
                embedded_sigs = list(reader.embedded_signatures or [])
            except Exception as exc:  # noqa: BLE001
                logger.info("embedded_signatures access failed: %s", exc)
                embedded_sigs = []

            if not embedded_sigs:
                suggests_signed, hint = _producer_suggests_signature(pdf_path)
                if suggests_signed:
                    flags.append(
                        _make_flag(
                            "signature_missing_when_expected",
                            "low",
                            (
                                "Metadata gợi ý tài liệu này từng được ký số "
                                f"(dấu hiệu: '{hint}') nhưng không tìm thấy chữ ký số nhúng."
                            ),
                            {"hint": hint, "signature_count": 0},
                        )
                    )
                return flags

            # Use a permissive ValidationContext — we deliberately skip CA trust chain
            # checks. We only care about cryptographic intactness here.
            try:
                vc = ValidationContext(allow_fetching=False, revocation_mode="soft-fail")
            except Exception as exc:  # noqa: BLE001
                logger.debug("ValidationContext init failed, using None: %s", exc)
                vc = None  # type: ignore[assignment]

            for idx, sig in enumerate(embedded_sigs):
                signer_summary = _summarize_signer(sig)
                signer_summary["index"] = idx

                # ---- Validate ----
                status = None
                validation_error: str | None = None
                try:
                    status = validate_pdf_signature(sig, signer_validation_context=vc)
                except Exception as exc:  # noqa: BLE001
                    # pyHanko throws SignatureValidationError, MisleadingDataError, etc.
                    validation_error = f"{type(exc).__name__}: {exc}"
                    logger.info("validate_pdf_signature failed (sig %d): %s", idx, validation_error)

                intact = bool(getattr(status, "intact", False)) if status is not None else False
                valid = bool(getattr(status, "valid", False)) if status is not None else False
                ts_status = getattr(status, "timestamp_validity", None) if status is not None else None
                ts_valid = bool(getattr(ts_status, "valid", False)) if ts_status is not None else False

                evidence_base = {
                    **signer_summary,
                    "intact": intact,
                    "valid": valid,
                    "timestamp_valid": ts_valid,
                }
                if validation_error:
                    evidence_base["validation_error"] = validation_error

                # ---- Flag: signature broken ----
                if status is None or not intact:
                    flags.append(
                        _make_flag(
                            "signature_invalid",
                            "high",
                            (
                                f"Chữ ký số #{idx} không khớp với nội dung tài liệu "
                                "(signature math thất bại) — tài liệu có thể đã bị sửa sau khi ký."
                            ),
                            evidence_base,
                        )
                    )
                    # Even though intact failed, still probe for post-signing mods below.

                # ---- Flag: modifications after signing ----
                modified_after, mod_evidence = _detect_modifications_after_signing(reader, sig)
                if modified_after:
                    severity: Severity = "high"
                    flags.append(
                        _make_flag(
                            "modifications_after_signing",
                            severity,
                            (
                                f"Tài liệu có chỉnh sửa SAU KHI ký chữ ký số #{idx} — "
                                "đây là dấu hiệu giả mạo nghiêm trọng."
                            ),
                            {**signer_summary, **mod_evidence},
                        )
                    )

                # ---- Flag: positive signal (signature present and valid) ----
                if status is not None and intact and valid and not modified_after:
                    flags.append(
                        _make_flag(
                            "signature_present_and_valid",
                            "low",
                            (
                                f"Chữ ký số #{idx} hợp lệ và khớp với nội dung tài liệu"
                                + (" (có dấu thời gian hợp lệ)." if ts_valid else ".")
                            ),
                            evidence_base,
                        )
                    )
                elif status is not None and intact and not valid and not modified_after:
                    # Intact but untrusted (likely self-signed or unknown CA).
                    # Still a useful positive signal — combiner can downweight.
                    flags.append(
                        _make_flag(
                            "signature_present_and_valid",
                            "low",
                            (
                                f"Chữ ký số #{idx} khớp nội dung nhưng không xác minh được "
                                "chuỗi tin cậy (self-signed hoặc CA chưa biết)."
                            ),
                            {**evidence_base, "trust_chain": "untrusted"},
                        )
                    )

    except Exception as exc:  # noqa: BLE001
        # Final safety net — detector must NEVER throw.
        logger.exception("detect_signature crashed on %s: %s", pdf_path, exc)
        return flags

    return flags
