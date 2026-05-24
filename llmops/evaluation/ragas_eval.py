#!/usr/bin/env python3
"""
Evaluate the RAG pipeline against a golden Q&A set using RAGAS metrics.

Usage:
    python -m llmops.evaluation.ragas_eval
    python -m llmops.evaluation.ragas_eval --threshold 0.7
    python -m llmops.evaluation.ragas_eval --threshold 0.7 --limit 10
"""
import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

from langchain_groq import ChatGroq
from ragas import EvaluationDataset, SingleTurnSample, evaluate
from ragas.llms import LangchainLLMWrapper
from ragas.metrics.collections import answer_relevancy, context_recall, faithfulness

from app.config import get_settings
from app.rag.chain import query_chain
from app.rag.vector_store import FAISSVectorStore

_GOLDEN_QA = Path("data/eval/golden_qa.json")
_RESULTS_DIR = Path("llmops/evaluation/results")
_METRICS = [faithfulness, answer_relevancy, context_recall]
_METRIC_NAMES = ["faithfulness", "answer_relevancy", "context_recall"]


def _load_questions(path: Path) -> list[dict]:
    with open(path) as f:
        return json.load(f)["questions"]


def _run_rag(question: str, store: FAISSVectorStore, k: int = 5) -> tuple[str, list[str]]:
    hits = store.similarity_search(question, k=k)
    chunks = [chunk for chunk, _ in hits]
    if not chunks:
        return "", []
    answer, _ = query_chain(question, chunks)
    return answer, [c.text for c in chunks]


def _build_dataset(questions: list[dict], store: FAISSVectorStore) -> EvaluationDataset:
    samples = []
    for i, q in enumerate(questions, 1):
        print(f"  [{i}/{len(questions)}] {q['id']}: {q['question'][:60]}...")
        answer, contexts = _run_rag(q["question"], store)
        samples.append(
            SingleTurnSample(
                user_input=q["question"],
                response=answer,
                retrieved_contexts=contexts,
                reference=q["ground_truth"],
            )
        )
    return EvaluationDataset(samples=samples)


def _nanmean(values: list[float]) -> float:
    valid = [v for v in values if not math.isnan(v)]
    return sum(valid) / len(valid) if valid else float("nan")


def _write_report(
    result,
    questions: list[dict],
    output_dir: Path,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_path = output_dir / f"ragas_{ts}.json"

    per_question_scores: dict[str, list[float]] = {m: result[m] for m in _METRIC_NAMES}
    aggregate = {m: _nanmean(per_question_scores[m]) for m in _METRIC_NAMES}

    per_question = [
        {
            "id": q["id"],
            "document": q["document"],
            "document_type": q["document_type"],
            "answer_type": q["answer_type"],
            "question": q["question"],
            "ground_truth": q["ground_truth"],
            **{m: per_question_scores[m][i] for m in _METRIC_NAMES},
        }
        for i, q in enumerate(questions)
    ]

    report = {
        "timestamp": ts,
        "num_questions": len(questions),
        "aggregate": aggregate,
        "per_question": per_question,
    }

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(description="RAGAS evaluation for the financial RAG pipeline")
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        metavar="SCORE",
        help="Exit with code 1 if any metric's mean score falls below this value (0–1).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Evaluate only the first N questions (useful for quick smoke tests).",
    )
    args = parser.parse_args()

    settings = get_settings()

    questions = _load_questions(_GOLDEN_QA)
    if args.limit:
        questions = questions[: args.limit]
    print(f"Loaded {len(questions)} questions from {_GOLDEN_QA}")

    index_path = Path(settings.faiss_index_path)
    if not index_path.exists():
        print(
            f"ERROR: FAISS index not found at '{index_path}'. "
            "Run scripts/index_to_s3.py or scripts/ingest_sample_docs.py first.",
            file=sys.stderr,
        )
        sys.exit(1)
    store = FAISSVectorStore.load_from_disk(index_path)
    print(f"Loaded FAISS index ({store.num_documents} chunks)")

    print("\nRunning RAG pipeline...")
    dataset = _build_dataset(questions, store)

    ragas_llm = LangchainLLMWrapper(ChatGroq(model="llama-3.1-8b-instant", temperature=0))

    print("\nRunning RAGAS evaluation...")
    result = evaluate(
        dataset=dataset,
        metrics=_METRICS,
        llm=ragas_llm,
        show_progress=True,
        raise_exceptions=False,
    )

    report_path = _write_report(result, questions, _RESULTS_DIR)
    print(f"\nReport saved → {report_path}")

    print("\n--- Aggregate Scores ---")
    failed = False
    for metric in _METRIC_NAMES:
        score = _nanmean(result[metric])
        flag = ""
        if args.threshold is not None and score < args.threshold:
            flag = f"  ✗ BELOW THRESHOLD ({args.threshold})"
            failed = True
        print(f"  {metric:<25} {score:.4f}{flag}")

    if failed:
        print(f"\nFAIL: one or more metrics below threshold {args.threshold}", file=sys.stderr)
        sys.exit(1)

    print("\nPASS")


if __name__ == "__main__":
    main()
