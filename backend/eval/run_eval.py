"""Evaluate LeadService on 50 labelled leads.
Run from backend/:  python -m eval.run_eval
NOTE: Groq free tier = 10 RPM. Script sleeps 7s between leads.
"""
import json
import time
from collections import defaultdict
from pathlib import Path

from app.schemas.lead import LeadCreate
from app.services.lead_service import LeadService

AUTO_THRESHOLD = 0.7
LABELS = ["Hot", "Warm", "Cold"]
EVAL_FILE = Path(__file__).parent / "leads_eval.json"
SLEEP_SECONDS = 7


def evaluate(path: Path = EVAL_FILE) -> dict:
    rows = json.loads(path.read_text(encoding="utf-8"))
    total = correct = 0
    auto_total = auto_correct = 0
    fallback_count = 0
    stats = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    errors = []

    for idx, row in enumerate(rows, 1):
        truth = row["expected_category"]
        lead = LeadCreate(**row["lead"])

        # Rate-limit se bachne ke liye call se pehle sleep
        if idx > 1:
            time.sleep(SLEEP_SECONDS)

        pred, used_fallback = LeadService.classify_lead(lead)
        pred_label = pred.category.value

        if used_fallback:
            fallback_count += 1

        total += 1
        is_correct = pred_label == truth
        correct += int(is_correct)

        if pred.confidence >= AUTO_THRESHOLD and not used_fallback:
            auto_total += 1
            auto_correct += int(is_correct)

        if not is_correct:
            errors.append((idx, lead.name, truth, pred_label, pred.confidence, used_fallback))

        for label in LABELS:
            if pred_label == label and truth == label:
                stats[label]["tp"] += 1
            elif pred_label == label and truth != label:
                stats[label]["fp"] += 1
            elif pred_label != label and truth == label:
                stats[label]["fn"] += 1

        if idx % 10 == 0 or idx == total:
            print(f"  ... {idx}/{total} done (fallback so far: {fallback_count})")

    accuracy = correct / total if total else 0
    auto_accuracy = auto_correct / auto_total if auto_total else 0

    print(f"\nTotal labelled leads: {total}")
    print(f"Fallback used: {fallback_count}/{total}")
    print(f"Overall accuracy: {accuracy:.2%} ({correct}/{total})")
    print(f"Auto-approved (confidence >= {AUTO_THRESHOLD} & no fallback): "
          f"{auto_total}/{total} ({auto_total/total:.1%}), accuracy: {auto_accuracy:.2%}")
    print("-" * 65)
    print(f"{'Class':6s} {'Precision':10s} {'Recall':10s} {'F1':8s}")
    for label in LABELS:
        tp, fp, fn = stats[label]["tp"], stats[label]["fp"], stats[label]["fn"]
        precision = tp / (tp + fp) if (tp + fp) else 0
        recall = tp / (tp + fn) if (tp + fn) else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0
        print(f"{label:6s} {precision:<10.2f} {recall:<10.2f} {f1:<8.2f}")

    if errors:
        print("\nMisclassified leads:")
        for idx, name, truth, pred, conf, fb in errors:
            print(f"  #{idx} {name}: truth={truth}, pred={pred}, conf={conf:.2f}, fallback={fb}")

    return {"total": total, "accuracy": accuracy, "auto_approved": auto_total, "auto_accuracy": auto_accuracy}


if __name__ == "__main__":
    evaluate()