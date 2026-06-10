"""Flag combiner: aggregate detector flags into a final verdict.

This module takes the list of `Flag` dicts emitted by the detector pipeline
and reduces them to a single risk verdict for the PDF being analysed.

The combiner is intentionally simple and explainable: weights per severity
are summed, normalised to a [0.0, 1.0] score, and a verdict is chosen from
a small set of human-readable rules.  All thresholds and weights can be
overridden via environment variables so the operations team can re-tune
sensitivity without redeploying code.

Environment variables (all optional):
    PDFFORENSIC_WEIGHT_HIGH    (default 0.6)
    PDFFORENSIC_WEIGHT_MEDIUM  (default 0.3)
    PDFFORENSIC_WEIGHT_LOW     (default 0.1)
    PDFFORENSIC_SCORE_DIVISOR  (default 2.0)  -- score = total / divisor, capped at 1.0
    PDFFORENSIC_MIN_MEDIUM_FOR_HIGH_RISK  (default 3)
    PDFFORENSIC_MIN_FLAGS_FOR_REVIEW      (default 3)
"""

from __future__ import annotations

import logging
import os
from typing import Any, Literal, TypedDict

logger = logging.getLogger(__name__)

Severity = Literal["low", "medium", "high"]
Verdict = Literal["clean", "review_required", "high_risk"]


class Flag(TypedDict):
    """A single forensic signal produced by a detector."""

    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


class CombinedResult(TypedDict):
    """Aggregated output returned to the API layer."""

    verdict: Verdict
    score: float
    summary: str


def _env_float(name: str, default: float) -> float:
    """Read a float from env, falling back to ``default`` on missing/bad values."""
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning("Invalid float for %s=%r, using default %s", name, raw, default)
        return default


def _env_int(name: str, default: int) -> int:
    """Read an int from env, falling back to ``default`` on missing/bad values."""
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("Invalid int for %s=%r, using default %s", name, raw, default)
        return default


def _load_weights() -> dict[Severity, float]:
    """Severity → weight mapping, overridable via env vars."""
    return {
        "high": _env_float("PDFFORENSIC_WEIGHT_HIGH", 0.6),
        "medium": _env_float("PDFFORENSIC_WEIGHT_MEDIUM", 0.3),
        "low": _env_float("PDFFORENSIC_WEIGHT_LOW", 0.1),
    }


def combine_flags(flags: list[Flag]) -> CombinedResult:
    """Aggregate a list of detector flags into a verdict.

    Args:
        flags: Flags produced by the detector pipeline.  May be empty.

    Returns:
        A dict with keys:
            - ``verdict``: ``"clean"`` | ``"review_required"`` | ``"high_risk"``
            - ``score``: float in [0.0, 1.0], rounded to 3 decimals
            - ``summary``: short Vietnamese explanation suitable for the UI

    Rules (defaults):
        * Any ``high`` flag, OR 3+ ``medium`` flags → ``high_risk``.
        * 1+ ``medium`` flag, OR 3+ flags total → ``review_required``.
        * Otherwise → ``clean``.
        * Score = (Σ severity weights) / divisor, capped at 1.0.
    """
    weights = _load_weights()
    score_divisor = _env_float("PDFFORENSIC_SCORE_DIVISOR", 2.0)
    if score_divisor <= 0:
        logger.warning("Non-positive score divisor %s, falling back to 2.0", score_divisor)
        score_divisor = 2.0

    min_medium_for_high_risk = _env_int("PDFFORENSIC_MIN_MEDIUM_FOR_HIGH_RISK", 3)
    min_flags_for_review = _env_int("PDFFORENSIC_MIN_FLAGS_FOR_REVIEW", 3)

    # Count by severity in a single pass; unknown severities are logged and ignored.
    by_sev: dict[Severity, int] = {"high": 0, "medium": 0, "low": 0}
    total_weight = 0.0
    for f in flags:
        sev = f.get("severity")  # type: ignore[assignment]
        if sev not in by_sev:
            logger.warning(
                "Unknown severity %r from detector %r (flag id=%r); skipping",
                sev,
                f.get("detector"),
                f.get("id"),
            )
            continue
        by_sev[sev] += 1
        total_weight += weights[sev]

    score = min(total_weight / score_divisor, 1.0)

    has_high = by_sev["high"] > 0
    n_medium = by_sev["medium"]
    n_total = by_sev["high"] + by_sev["medium"] + by_sev["low"]

    if has_high or n_medium >= min_medium_for_high_risk:
        verdict: Verdict = "high_risk"
    elif n_medium >= 1 or n_total >= min_flags_for_review:
        verdict = "review_required"
    else:
        verdict = "clean"

    summary = _build_summary_vi(by_sev, verdict)

    return {
        "verdict": verdict,
        "score": round(score, 3),
        "summary": summary,
    }


def _build_summary_vi(by_sev: dict[Severity, int], verdict: Verdict) -> str:
    """Compose the Vietnamese, human-readable summary string."""
    header = (
        f"{by_sev['high']} cảnh báo cao, "
        f"{by_sev['medium']} trung bình, "
        f"{by_sev['low']} thấp. "
    )
    if verdict == "high_risk":
        tail = "Khuyến nghị NGỪNG xử lý + thực hiện kiểm tra thủ công."
    elif verdict == "review_required":
        tail = "Cần xem xét lại bởi nhân viên có thẩm quyền."
    else:
        tail = "Không phát hiện tín hiệu bất thường."
    return header + tail
