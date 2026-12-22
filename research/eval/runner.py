"""Reproducible CLI evaluation runner for AI08 (`E1_BASIC`, `E2_CONTEXT`, `E3_COORDINATED`)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Allow running directly as `python research/eval/runner.py`.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from research.eval.metrics import (  # noqa: E402
    aggregate_mode_results,
    paired_group_bootstrap,
    score_case,
)

MODE_TO_API: dict[str, str] = {
    "E1_BASIC": "basic_retrieval",
    "E2_CONTEXT": "context_aware",
    "E3_COORDINATED": "coordinated",
}


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                rows.append(json.loads(stripped))
    return rows


def _source_fingerprint() -> str:
    h = hashlib.sha256()
    for rel in (
        "backend/app/ai/context.py",
        "backend/app/ai/components.py",
        "backend/app/ai/coordinator.py",
        "backend/app/ai/generator.py",
        "backend/app/ai/verifier.py",
    ):
        p = _REPO_ROOT / rel
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def _post_chat(
    opener: urllib.request.OpenerDirector,
    base_url: str,
    *,
    message: str,
    conversation_id: str | None,
    coordinator_mode: str,
    timeout: int,
) -> dict[str, Any]:
    body = {
        "conversation_id": conversation_id,
        "message": message,
        "coordinator_mode": coordinator_mode,
    }
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/v1/ai/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(req, timeout=timeout) as resp:
        return dict(json.loads(resp.read().decode("utf-8")))


def run_mode(
    *,
    mode_label: str,
    cases: list[dict[str, Any]],
    out_file: Path,
    base_url: str,
    timeout: int,
    run_id: str,
    resume: bool,
) -> list[dict[str, Any]]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    existing: list[dict[str, Any]] = []
    done_ids: set[str] = set()
    if resume and out_file.exists():
        existing = _load_jsonl(out_file)
        done_ids = {str(r["case_id"]) for r in existing}

    conv_by_group: dict[str, str] = {}
    api_mode = MODE_TO_API[mode_label]
    results = list(existing)

    # Ensure deterministic group & turn ordering.
    ordered = sorted(cases, key=lambda c: (str(c["group_id"]), int(c["turn_index"])))
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with out_file.open("a", encoding="utf-8") as fh:
        for case in ordered:
            cid = str(case["case_id"])
            if cid in done_ids:
                continue
            gid = str(case["group_id"])
            # E1_BASIC is strictly single-turn: never reuse conversation_id.
            conv_id = None if mode_label == "E1_BASIC" else conv_by_group.get(gid)
            t0 = time.monotonic()
            error_msg: str | None = None
            resp_data: dict[str, Any]
            try:
                resp_data = _post_chat(
                    opener,
                    base_url,
                    message=str(case["question"]),
                    conversation_id=conv_id,
                    coordinator_mode=api_mode,
                    timeout=timeout,
                )
                if mode_label != "E1_BASIC" and isinstance(resp_data.get("conversation_id"), str):
                    conv_by_group[gid] = resp_data["conversation_id"]
            except Exception as exc:
                error_msg = f"{type(exc).__name__}: {exc}"
                resp_data = {"status": "error", "answer": "", "evidence": [], "execution_trace": {}}
            latency_ms = round((time.monotonic() - t0) * 1000)

            tr = resp_data.get("execution_trace") or {}
            scores = score_case(case, resp_data)
            record: dict[str, Any] = {
                "run_id": run_id,
                "case_id": cid,
                "group_id": gid,
                "turn_index": int(case["turn_index"]),
                "category": case["category"],
                "answerability": case["answerability"],
                "mode": mode_label,
                "question": case["question"],
                "status": resp_data.get("status"),
                "answer": resp_data.get("answer"),
                "evidence_ids": [e.get("id") for e in (resp_data.get("evidence") or [])],
                "source_ids": [e.get("source_id") for e in (resp_data.get("evidence") or [])],
                "components_run": tr.get("components_run") or [],
                "derived_evidence_ids": tr.get("derived_evidence_ids") or [],
                "latency_ms": latency_ms,
                "error": error_msg,
                "scores": scores,
            }
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            fh.flush()
            results.append(record)
            print(
                f"  [{mode_label}] {cid}: status={record['status']} "
                f"ok={scores['full_correct']} fb={scores['fallback_used']} ({latency_ms}ms)",
                flush=True,
            )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="AI08 Reproducible Evaluation Runner")
    parser.add_argument("--config", default="research/config/ai08_frozen_config.json")
    parser.add_argument("--mode", default="all", choices=["E1_BASIC", "E2_CONTEXT", "E3_COORDINATED", "all"])
    parser.add_argument("--split", default="held_out", choices=["held_out", "dev", "all"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--run-id", default="")
    parser.add_argument("--output-dir", default="research/results")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg = json.loads((_REPO_ROOT / args.config).read_text(encoding="utf-8"))
    bench_path = _REPO_ROOT / str(cfg["benchmark_file"])
    all_cases = _load_jsonl(bench_path)
    cases = (
        all_cases
        if args.split == "all"
        else [c for c in all_cases if c.get("split") == args.split]
    )
    if args.limit > 0:
        cases = cases[: args.limit]

    modes = ["E1_BASIC", "E2_CONTEXT", "E3_COORDINATED"] if args.mode == "all" else [args.mode]
    run_id = args.run_id or f"ai08_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"
    out_dir = _REPO_ROOT / args.output_dir / run_id

    print(
        f"AI08 run_id={run_id} split={args.split} n_cases={len(cases)} "
        f"modes={modes} src_fp={_source_fingerprint()}"
    )
    if args.dry_run:
        for m in modes:
            print(f"  [DRY RUN] would evaluate {len(cases)} cases in mode {m} -> {out_dir / f'{m}.jsonl'}")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    mode_records: dict[str, list[dict[str, Any]]] = {}
    aggregates: dict[str, dict[str, Any]] = {}
    for m in modes:
        mode_records[m] = run_mode(
            mode_label=m,
            cases=cases,
            out_file=out_dir / f"{m}.jsonl",
            base_url=args.base_url,
            timeout=int(cfg.get("request_timeout_seconds", 180)),
            run_id=run_id,
            resume=args.resume,
        )
        aggregates[m] = aggregate_mode_results(mode_records[m])

    paired: dict[str, Any] = {}
    if "E1_BASIC" in mode_records and "E2_CONTEXT" in mode_records:
        paired["E2_minus_E1"] = paired_group_bootstrap(
            mode_records["E1_BASIC"],
            mode_records["E2_CONTEXT"],
            iterations=int(cfg.get("bootstrap_iterations", 1000)),
            seed=int(cfg.get("bootstrap_seed", 42)),
        )
    if "E2_CONTEXT" in mode_records and "E3_COORDINATED" in mode_records:
        paired["E3_minus_E2"] = paired_group_bootstrap(
            mode_records["E2_CONTEXT"],
            mode_records["E3_COORDINATED"],
            iterations=int(cfg.get("bootstrap_iterations", 1000)),
            seed=int(cfg.get("bootstrap_seed", 42)),
        )
    if "E1_BASIC" in mode_records and "E3_COORDINATED" in mode_records:
        paired["E3_minus_E1"] = paired_group_bootstrap(
            mode_records["E1_BASIC"],
            mode_records["E3_COORDINATED"],
            iterations=int(cfg.get("bootstrap_iterations", 1000)),
            seed=int(cfg.get("bootstrap_seed", 42)),
        )

    summary = {
        "run_id": run_id,
        "source_fingerprint": _source_fingerprint(),
        "config": cfg,
        "split": args.split,
        "n_cases": len(cases),
        "benchmark_sha256": hashlib.sha256(bench_path.read_bytes()).hexdigest(),
        "modes": aggregates,
        "paired_bootstrap_full_correct": paired,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Saved summary to {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
