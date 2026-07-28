"""CLI entry point for retrieval evaluation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from loguru import logger

from scholarmind.api.dependencies import (
    get_analysis_service,
    get_retrieval_service,
)
from scholarmind.evaluation.runner import EvaluationRunner
from scholarmind.evaluation.schemas import QAPair
from scholarmind.retrieval.schemas import RetrievalMode


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run retrieval evaluation over a QA dataset.",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        required=True,
        help="Path to JSON file with a list of QAPair objects.",
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=[m.value for m in RetrievalMode],
        default=RetrievalMode.DENSE.value,
        help="Retrieval mode.",
    )
    parser.add_argument("--top-k", type=int, default=5, help="Top-k retrieval depth.")
    parser.add_argument(
        "--run-qa",
        action="store_true",
        help="Also run QA and measure citation coverage and weak-context rate.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/eval_report.json"),
        help="Where to write the JSON report.",
    )
    return parser.parse_args(argv)


def _load_dataset(path: Path) -> list[QAPair]:
    if not path.exists():
        raise FileNotFoundError(f"dataset not found: {path}")

    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("dataset must be a JSON list of QA pair objects")

    return [QAPair.model_validate(item) for item in raw]


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    logger.info(f"loading dataset from {args.dataset}")
    pairs = _load_dataset(args.dataset)
    logger.info(f"loaded {len(pairs)} QA pairs")

    retrieval = get_retrieval_service()
    analysis = get_analysis_service() if args.run_qa else None

    runner = EvaluationRunner(
        retrieval_service=retrieval,
        analysis_service=analysis,
    )
    report = runner.run(
        qa_pairs=pairs,
        mode=RetrievalMode(args.mode),
        top_k=args.top_k,
        run_qa=args.run_qa,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        report.model_dump_json(indent=2),
        encoding="utf-8",
    )
    logger.info(f"wrote evaluation report to {args.output}")
    logger.info(
        f"mode={report.mode.value} top_k={report.top_k} "
        f"P@k={report.mean_precision_at_k:.3f} "
        f"R@k={report.mean_recall_at_k:.3f} "
        f"MRR={report.mean_mrr:.3f} "
        f"nDCG@k={report.mean_ndcg_at_k:.3f}"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())