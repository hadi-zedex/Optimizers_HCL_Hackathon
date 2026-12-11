"""Offline held-out evaluation. Run as python -m scripts.evaluate_demo."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from src.backend.analysis import plan
from src.backend.contract import ROOT, timestamp
from src.backend.inbox import dataset_intake
from src.backend.knowledge import DATA, Knowledge, csv_rows
from src.backend.store import Store
from src.backend.workflow import current_snapshot, sources_at


def classification_report_for(expected, observed):
    labels = sorted(set(expected) | set(observed))
    return {
        "accuracy": accuracy_score(expected, observed),
        "labels": labels,
        "confusion_matrix": confusion_matrix(expected, observed, labels=labels).tolist(),
        "per_label": classification_report(expected, observed, labels=labels, output_dict=True, zero_division=0),
    }


def ranking_metrics(rows):
    if not rows:
        return {"queries": 0}
    return {
        "queries": len(rows),
        **{f"precision_at_{k}": mean(len(set(rank[:k]) & relevant) / k for rank, relevant in rows)
           for k in (3, 10)},
        **{f"recall_at_{k}": mean(len(set(rank[:k]) & relevant) / len(relevant) for rank, relevant in rows)
           for k in (3, 10)},
        "mrr_at_10": mean(next((1 / i for i, item in enumerate(rank[:10], 1) if item in relevant), 0)
                          for rank, relevant in rows),
    }


def evaluate(store, mode):
    store.initialize()
    knowledge = Knowledge(store, mode)
    knowledge.initialize()
    with store.transaction() as db:
        version = current_snapshot(db)
        sources = sources_at(db, version)
    index = knowledge.load_index(version, sources.values())
    rows = csv_rows(ROOT / "data/it_ticket_evaluation_v1/answer_key.csv")
    answers = {row["ticket_id"]: row for row in rows if row["set"] == "evaluation"}
    clusters = defaultdict(set)
    for row in rows:
        if row["set"] == "historical" and row["ticket_id"] in index.sources and row["cluster_id"]:
            clusters[row["cluster_id"]].add(row["ticket_id"])

    cases, hybrid, keyword = [], [], []
    gate_outcomes, gate_comparison = Counter(), Counter()
    for row in csv_rows(DATA / "evaluation_tickets.csv"):
        ticket_id = row["ticket_id"]
        answer = answers[ticket_id]
        expected_category, expected_subcategory = answer["label_reviewed"].split(" / ", 1)
        ticket = dataset_intake(row)
        ticket["exact_error"] = None
        prediction, trace, candidates, reason, _ = plan(ticket, knowledge, index)
        outcome = reason or "recommend"
        gate_outcomes[outcome] += 1
        expected = answer["expected_escalation_reason"] or answer["expected_decision"]
        if answer["scenario_type"] != "restricted":
            gate_comparison["matched" if expected == outcome else "different"] += 1
        relevant = clusters[answer["cluster_id"]] - set(filter(None, [answer["lookalike_ticket_id"]]))
        ranked_ids = [item["source_id"] for item in trace]
        keywords = sorted((item for item in trace if item["keyword_rank"]), key=lambda item: item["keyword_rank"])
        keyword_ids = [item["source_id"] for item in keywords]
        if relevant:
            hybrid.append((ranked_ids, relevant))
            keyword.append((keyword_ids, relevant))
        cases.append({
            "ticket_id": ticket_id, "scenario_type": answer["scenario_type"],
            "expected_category": expected_category, "expected_subcategory": expected_subcategory,
            "expected_priority": row["priority"], "prediction": prediction,
            "expected_gate": expected, "observed_gate": outcome,
            "candidate_ids": [item["source_id"] for item in candidates],
            "designated_lookalike": answer["lookalike_ticket_id"] or None,
            "hybrid_rank": ranked_ids[:10], "keyword_rank": keyword_ids[:10],
        })

    labels = {field: classification_report_for(
        [case[f"expected_{field}"] for case in cases],
        [case["prediction"][field] for case in cases],
    ) for field in ("category", "subcategory", "priority")}
    hard_negatives = [case for case in cases if case["scenario_type"] == "hard_negative"
                      and case["designated_lookalike"]]
    lookalikes = {
        "queries": len(hard_negatives),
        **{f"lookalikes_at_{k}": sum(case["designated_lookalike"] in case["hybrid_rank"][:k]
                                    for case in hard_negatives) for k in (3, 10)},
    }
    return {
        "dataset_version": "1.0.0", "index_version": version, "retrieval": knowledge.embedding_version,
        "holdout_cases": len(cases), "classification": labels,
        "duplicate_retrieval": {"hybrid": ranking_metrics(hybrid), "keyword_only": ranking_metrics(keyword)},
        "hard_negative_retrieval": lookalikes,
        "applicability_gate": {
            "outcomes": dict(gate_outcomes),
            "nonrestricted_reference_agreement": dict(gate_comparison),
            "note": "Comparison uses original scenario labels and stops before generation. It is not a usefulness rating.",
        },
        "cases": cases,
    }


def summarize_trials(path):
    """Aggregate timed human trials; unresolved trials stay outside the MTTR denominator."""
    trials = csv_rows(path)
    groups = defaultdict(list)
    paired = Counter()
    for row in trials:
        mode = row["mode"].strip().lower()
        pair = row["pair_id"].strip()
        if mode not in ("manual", "assisted") or not pair:
            raise ValueError("Every trial needs a pair_id and a manual or assisted mode.")
        if not timestamp_is_aware(row["started_at"]) or (
            row["resolved_at"] and not timestamp_is_aware(row["resolved_at"])
        ):
            raise ValueError("Trial timestamps need an explicit UTC offset.")
        seconds = ((timestamp(row["resolved_at"]) - timestamp(row["started_at"])).total_seconds()
                   if row["resolved_at"] else None)
        if seconds is not None and not 0 <= seconds <= 600:
            raise ValueError("Resolved trials must end within the ten-minute limit.")
        paired[pair, mode] += 1
        groups[mode].append(seconds)
    if len(trials) != 10 or len({pair for pair, _ in paired}) != 5 or any(
        paired[pair, mode] != 1 for pair, _ in paired for mode in ("manual", "assisted")
    ):
        raise ValueError("Supply five pairs with exactly one manual and one assisted trial per pair.")
    result = {}
    for mode, data in groups.items():
        resolved = [value for value in data if value is not None]
        result[mode] = {"trials": len(data), "resolved": len(resolved), "unresolved": len(data) - len(resolved),
                        "mttr_seconds": mean(resolved) if resolved else None}
    manual, assisted = (result[mode]["mttr_seconds"] for mode in ("manual", "assisted"))
    result["manual_minus_assisted_seconds"] = manual - assisted if manual is not None and assisted is not None else None
    return result


def timestamp_is_aware(value):
    from datetime import datetime

    return datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--retrieval", choices=["tfidf", "bge"], default="tfidf")
    parser.add_argument("--trials", type=Path, help="Optional timed analyst CSV for the manual and assisted comparison.")
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        store = Store(f"sqlite:///{Path(folder) / 'evaluation.db'}")
        report = evaluate(store, args.retrieval)
    report["timed_mttr"] = summarize_trials(args.trials) if args.trials else None
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Evaluated {report['holdout_cases']} held-out tickets. Saved report to {args.output}.")


if __name__ == "__main__":
    main()
