"""End-to-end test runner for the PDFForensicMVP pipeline.

Usage:
    python tests/test_pipeline.py

What it does:
1. Discovers every PDF under ``demo_pdfs/``.
2. Runs all 9 detectors against each PDF.
3. Aggregates flags through ``app.combiner.combine`` to obtain a verdict.
4. Prints a per-file table (filename | flags | verdict | execution_ms).
5. Cross-references each file with the ``LABELS`` dict imported from
   ``tests.gen_demo_pdfs`` to compute TP / TN / FP / FN.
6. Prints a confusion matrix and precision / recall metrics.
7. Gating: exits 0 when precision >= 0.7 AND recall >= 0.6, otherwise 1.

The runner is intentionally dependency-light (no rich/tabulate); ASCII only.
"""

from __future__ import annotations

import importlib
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable

# --------------------------------------------------------------------------- #
# Path setup — make ``app``, ``detectors`` and ``tools`` importable when this
# file is invoked directly via ``python tests/test_pipeline.py``.
# --------------------------------------------------------------------------- #
THIS_FILE = Path(__file__).resolve()
PROJECT_ROOT = THIS_FILE.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEMO_DIR = PROJECT_ROOT / "demo_pdfs"

# --------------------------------------------------------------------------- #
# Detector registry — the 9 canonical detectors. Each module must expose a
# ``detect(pdf_path: Path) -> list[Flag]`` function.
# --------------------------------------------------------------------------- #
DETECTOR_MODULES: list[str] = [
    "detectors.detect_eof_revisions",
    "detectors.detect_metadata",
    "detectors.detect_fonts",
    "detectors.detect_text_anomalies",
    "detectors.detect_xref_structure",
    "detectors.detect_signature",
    "detectors.detect_image_forensics",
    "detectors.detect_object_anomalies",
    "detectors.detect_producer_history",
]


def _import_detectors() -> list[tuple[str, Callable[[Path], list[dict[str, Any]]]]]:
    """Import every detector module and return (name, detect_fn) pairs.

    Modules that fail to import are reported but do not abort the run — they
    are simply skipped so the rest of the pipeline can still be exercised.
    """
    loaded: list[tuple[str, Callable[[Path], list[dict[str, Any]]]]] = []
    for module_name in DETECTOR_MODULES:
        try:
            module = importlib.import_module(module_name)
            detect_fn = getattr(module, "detect", None)
            if not callable(detect_fn):
                print(f"[WARN] {module_name} has no callable 'detect' — skipped")
                continue
            loaded.append((module_name, detect_fn))
        except Exception as exc:  # pragma: no cover - diagnostic
            print(f"[WARN] failed to import {module_name}: {exc}")
    return loaded


def _import_combiner() -> Callable[[list[dict[str, Any]]], dict[str, Any]]:
    """Resolve the combiner callable.

    Preference order:
      1. ``app.combiner.combine``
      2. ``app.main.combine_flags``
    """
    try:
        combiner_mod = importlib.import_module("app.combiner")
        for attr in ("combine", "combine_flags", "aggregate"):
            fn = getattr(combiner_mod, attr, None)
            if callable(fn):
                return fn
    except Exception:
        pass

    try:
        main_mod = importlib.import_module("app.main")
        for attr in ("combine_flags", "combine", "aggregate"):
            fn = getattr(main_mod, attr, None)
            if callable(fn):
                return fn
    except Exception:
        pass

    raise RuntimeError(
        "Could not locate a combiner callable in app.combiner or app.main"
    )


def _import_labels() -> dict[str, str]:
    """Pull the ground-truth LABELS dict from tests.gen_demo_pdfs.

    Each value should be either ``"genuine"`` or ``"forged"`` (any other
    string is treated as ``"forged"`` for scoring purposes).
    """
    try:
        gen_mod = importlib.import_module("tests.gen_demo_pdfs")
        labels = getattr(gen_mod, "LABELS", None)
        if isinstance(labels, dict):
            return {str(k): str(v).lower() for k, v in labels.items()}
    except Exception as exc:
        print(f"[WARN] could not import LABELS from tests.gen_demo_pdfs: {exc}")
    return {}


# --------------------------------------------------------------------------- #
# Verdict extraction — combiners may return a dict or a bare string.
# --------------------------------------------------------------------------- #
def _extract_verdict(result: Any) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        for key in ("verdict", "status", "label"):
            if key in result and isinstance(result[key], str):
                return result[key]
    return "unknown"


def _is_risky(verdict: str) -> bool:
    return verdict in {"high_risk", "review_required"}


# --------------------------------------------------------------------------- #
# ASCII table helpers
# --------------------------------------------------------------------------- #
def _render_table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def sep() -> str:
        return "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def fmt(cells: list[str]) -> str:
        return (
            "| "
            + " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))
            + " |"
        )

    out = [sep(), fmt(headers), sep()]
    for row in rows:
        out.append(fmt(row))
    out.append(sep())
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Per-PDF execution
# --------------------------------------------------------------------------- #
def _run_one(
    pdf_path: Path,
    detectors: list[tuple[str, Callable[[Path], list[dict[str, Any]]]]],
    combiner: Callable[[list[dict[str, Any]]], Any],
) -> tuple[int, str, float]:
    """Run all detectors on ``pdf_path`` and return (flags, verdict, ms)."""
    all_flags: list[dict[str, Any]] = []
    started = time.perf_counter()
    for module_name, detect_fn in detectors:
        try:
            flags = detect_fn(pdf_path) or []
            if isinstance(flags, list):
                all_flags.extend(flags)
        except Exception as exc:  # detectors must not throw — be defensive
            print(f"   [detector {module_name} raised: {exc}]")
            traceback.print_exc(limit=1)
    try:
        result = combiner(all_flags)
    except Exception as exc:
        print(f"   [combiner raised: {exc}]")
        result = {"verdict": "unknown"}
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return len(all_flags), _extract_verdict(result), elapsed_ms


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #
def main() -> int:
    print("=" * 70)
    print("PDFForensicMVP — end-to-end pipeline test")
    print("=" * 70)

    if not DEMO_DIR.exists():
        print(f"[ERROR] demo dir not found: {DEMO_DIR}")
        return 1

    pdfs = sorted(DEMO_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"[ERROR] no PDFs found in {DEMO_DIR}")
        return 1

    detectors = _import_detectors()
    if not detectors:
        print("[ERROR] no detectors could be loaded")
        return 1
    print(f"Loaded {len(detectors)} detector module(s).")

    try:
        combiner = _import_combiner()
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1

    labels = _import_labels()
    if not labels:
        print("[WARN] no LABELS available — confusion matrix will be skipped")

    # ---- Per-PDF results ------------------------------------------------- #
    rows: list[list[str]] = []
    tp = tn = fp = fn = 0
    unknown_truth = 0

    for pdf_path in pdfs:
        flag_count, verdict, elapsed_ms = _run_one(pdf_path, detectors, combiner)
        rows.append(
            [
                pdf_path.name,
                str(flag_count),
                verdict,
                f"{elapsed_ms:7.1f}",
            ]
        )

        if not labels:
            continue

        truth = labels.get(pdf_path.name) or labels.get(pdf_path.stem)
        if truth is None:
            unknown_truth += 1
            continue

        risky = _is_risky(verdict)
        # Accept both verdict-style ("clean"/"high_risk") and class-style
        # ("genuine"/"forged") truth labels.
        truth_is_genuine = truth in ("genuine", "clean")
        if truth_is_genuine:
            if risky:
                fp += 1
            else:
                tn += 1
        else:  # treat everything non-genuine as forged
            if risky:
                tp += 1
            else:
                fn += 1

    print()
    print(_render_table(["filename", "flags", "verdict", "ms"], rows))

    if not labels:
        print("\nNo ground-truth labels — skipping confusion matrix + gating.")
        return 0

    if unknown_truth:
        print(f"\n[WARN] {unknown_truth} PDF(s) had no label in LABELS — excluded")

    # ---- Confusion matrix ------------------------------------------------ #
    print("\nConfusion matrix")
    print(
        _render_table(
            ["", "pred risky", "pred clean"],
            [
                ["actual forged ", str(tp), str(fn)],
                ["actual genuine", str(fp), str(tn)],
            ],
        )
    )

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    accuracy = (
        (tp + tn) / (tp + tn + fp + fn) if (tp + tn + fp + fn) else 0.0
    )

    print()
    print(f"  precision = {precision:.3f}   (gate >= 0.70)")
    print(f"  recall    = {recall:.3f}   (gate >= 0.60)")
    print(f"  accuracy  = {accuracy:.3f}")

    passed = precision >= 0.7 and recall >= 0.6
    print()
    print("RESULT:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
