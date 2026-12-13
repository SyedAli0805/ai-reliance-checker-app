"""Clean the NEST-Phish email corpus into a JSON file the study app can load.

Step 1 of dataset preparation: reads only ``final_email_dataset.csv`` (never
modified) and writes ``backend/data/emails.json``.

What it does to each email:
- drops exact duplicates (``legit81`` repeats ``legit77`` word for word)
- converts the date ("02/06/2025, 09:18:03 AM") to ISO 8601
- moves trailing "Attachment: <file>" lines out of the body into ``attachments``
- extracts URLs into ``links`` and re-fangs them ("nebulon[.]com" -> "nebulon.com")
  so the inbox shows realistic addresses; the app must render them non-clickable
- normalises line endings to "\n" and strips trailing whitespace per line
- adds ``pair_id`` / ``has_pair`` from the shared number in ``phishN`` / ``legitN``

Step 2 (difficulty): reads ``mean_accuracy`` and ``mean_confidence`` from
``email_level_human_summary.csv`` (30 unaided participants per email) and gives
every email a ``difficulty`` of easy / medium / hard:
- ranked separately within phishing and within legitimate emails, because
  phishing is harder overall (75% vs 89% correct); ranking them together would
  make "hard" almost all phishing and confound difficulty with the label
- higher accuracy = easier; ties (accuracy moves in steps of 1/30) are broken
  by mean confidence, higher = easier, then by record_id for determinism
- the ranking is cut into three equal thirds (remainder goes to the last band)

What it deliberately leaves alone:
- spelling mistakes and look-alike domains: they are phishing cues, not noise
- the six original cue annotations: they stay as published; where the body
  disagrees with an annotation, a note goes in ``annotation_notes`` instead

Usage (from backend/):  uv run python scripts/prepare_dataset.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SRC = BACKEND_DIR.parent / "dataset" / "final_email_dataset.csv"
DEFAULT_SUMMARY = BACKEND_DIR.parent / "dataset" / "email_level_human_summary.csv"
DIFFICULTY_BANDS = ["easy", "medium", "hard"]
DEFAULT_OUT = BACKEND_DIR / "data" / "emails.json"

CUES = [
    "has_link",
    "has_attachment",
    "has_generic_greeting",
    "has_urgent_language",
    "has_external_sender",
    "has_request_personal_information",
]

# Duplicates found by inspection: record_id to drop -> record_id it copies.
DUPLICATES = {"legit81": "legit77"}

ID_RE = re.compile(r"^(phish|legit)(\d+)$")
DATE_FMT = "%m/%d/%Y, %I:%M:%S %p"
ATTACHMENT_RE = re.compile(r"^\s*Attachment:\s*(.+?)\s*$")
# A URL with a scheme or www., or a bare defanged host such as hrportal.nebulon[.]com
LINK_RE = re.compile(r"(?:https?://|www\.)\S+|[\w.-]+\[\.\][\w./?=&%#-]*")
TRAILING_PUNCT = ".,;:!?)]'\""


def refang(text: str) -> str:
    return text.replace("[.]", ".")


def extract_links(body: str) -> list[str]:
    links = []
    for match in LINK_RE.findall(body):
        url = refang(match).rstrip(TRAILING_PUNCT)
        if url not in links:
            links.append(url)
    return links


def clean_body(raw: str) -> tuple[str, list[str]]:
    """Return the display body and the attachment file names."""
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    attachments, kept = [], []
    for line in lines:
        match = ATTACHMENT_RE.match(line)
        if match:
            attachments.append(match.group(1))
        else:
            kept.append(line.rstrip())
    body = refang("\n".join(kept)).strip("\n")
    return body, attachments


def clean_row(row: dict[str, str]) -> dict:
    record_id = row["record_id"].strip()
    match = ID_RE.match(record_id)
    if not match:
        raise ValueError(f"unexpected record_id {record_id!r}")
    label = row["true_label"].strip()
    if label != match.group(1):
        raise ValueError(f"{record_id}: label {label!r} does not match id prefix")

    cues = {c: row[c].strip() == "1" for c in CUES}
    total = int(row["total_signals"])
    if total != sum(cues.values()):
        raise ValueError(f"{record_id}: total_signals {total} != sum of cues")

    body, attachments = clean_body(row["body"])
    links = extract_links(row["body"])

    notes = []
    if links and not cues["has_link"]:
        notes.append("body contains a link but has_link=0")
    if not links and cues["has_link"]:
        notes.append("has_link=1 but no link found in body")
    if attachments and not cues["has_attachment"]:
        notes.append("body contains an attachment but has_attachment=0")
    if not attachments and cues["has_attachment"]:
        notes.append("has_attachment=1 but no attachment found in body")

    return {
        "id": record_id,
        "pair_id": int(match.group(2)),
        "has_pair": False,  # filled in once all rows are read
        "label": label,
        "theme": row["theme"].strip(),
        "sent_at": datetime.strptime(row["date"].strip(), DATE_FMT).isoformat(),
        "sender": row["sender"].strip(),
        "recipient": row["recipient"].strip(),
        "subject": row["subject"].strip(),
        "body": body,
        "links": links,
        "attachments": attachments,
        "cues": cues,
        "total_signals": total,
        "annotation_notes": notes,
        "body_raw": row["body"],
    }


def add_difficulty(emails: list[dict], summary: Path) -> dict:
    """Attach ``human_baseline`` and ``difficulty``; return per-band ranges."""
    with summary.open(encoding="utf-8", newline="") as fh:
        stats = {r["record_id"].strip(): r for r in csv.DictReader(fh)}

    for e in emails:
        row = stats.get(e["id"])
        if row is None:
            raise ValueError(f"{e['id']} missing from {summary.name}")
        if row["true_label"].strip() != e["label"]:
            raise ValueError(f"{e['id']}: label differs in {summary.name}")
        e["human_baseline"] = {
            "n_responses": int(row["n_responses"]),
            "mean_accuracy": round(float(row["mean_accuracy"]), 4),
            "mean_confidence": round(float(row["mean_confidence"]), 2),
        }

    bands: dict[str, dict] = {}
    for label in ("phish", "legit"):
        group = [e for e in emails if e["label"] == label]
        group.sort(
            key=lambda e: (
                -e["human_baseline"]["mean_accuracy"],
                -e["human_baseline"]["mean_confidence"],
                e["id"],
            )
        )
        n = len(group)
        cuts = [0, n // 3, 2 * n // 3, n]
        for i, band in enumerate(DIFFICULTY_BANDS):
            members = group[cuts[i] : cuts[i + 1]]
            for e in members:
                e["difficulty"] = band
            accs = [e["human_baseline"]["mean_accuracy"] for e in members]
            bands[f"{label}/{band}"] = {
                "count": len(members),
                "accuracy_min": min(accs),
                "accuracy_max": max(accs),
            }
    return bands


def prepare(src: Path, summary: Path = DEFAULT_SUMMARY) -> dict:
    raw_bytes = src.read_bytes()
    with src.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    removed = []
    emails = []
    seen_ids = set()
    for row in rows:
        rid = row["record_id"].strip()
        if rid in DUPLICATES:
            removed.append(
                {"id": rid, "reason": f"exact duplicate of {DUPLICATES[rid]}"}
            )
            continue
        if rid in seen_ids:
            raise ValueError(f"duplicate record_id {rid}")
        seen_ids.add(rid)
        emails.append(clean_row(row))

    # Guard against duplicates the list above does not know about.
    by_content: dict[tuple[str, str], str] = {}
    for e in emails:
        key = (e["subject"], e["body"])
        if key in by_content:
            raise ValueError(
                f"{e['id']} duplicates {by_content[key]}; add it to DUPLICATES"
            )
        by_content[key] = e["id"]

    labels_by_pair: dict[int, set[str]] = {}
    for e in emails:
        labels_by_pair.setdefault(e["pair_id"], set()).add(e["label"])
    for e in emails:
        e["has_pair"] = labels_by_pair[e["pair_id"]] == {"phish", "legit"}

    bands = add_difficulty(emails, summary)

    emails.sort(key=lambda e: (e["pair_id"], e["label"] != "phish"))

    return {
        "meta": {
            "source_file": src.name,
            "source_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "dataset": "NEST-Phish v1.0 (CC BY-SA 4.0), Winokur et al. 2026, arXiv:2609.04474",
            "rows_in_source": len(rows),
            "removed": removed,
            "counts": {
                "emails": len(emails),
                "phish": sum(e["label"] == "phish" for e in emails),
                "legit": sum(e["label"] == "legit" for e in emails),
                "complete_pairs": sum(
                    1 for v in labels_by_pair.values() if len(v) == 2
                ),
                "unpaired": sum(not e["has_pair"] for e in emails),
                "with_annotation_notes": sum(
                    bool(e["annotation_notes"]) for e in emails
                ),
            },
            "difficulty": {
                "source_file": summary.name,
                "method": "equal thirds within each label, ranked by mean_accuracy "
                "(desc), ties by mean_confidence (desc), then record_id",
                "bands": bands,
            },
        },
        "emails": emails,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    result = prepare(args.src, args.summary)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    meta = result["meta"]
    print(f"Wrote {args.out}")
    print(json.dumps(meta["counts"], indent=2))
    for name, b in meta["difficulty"]["bands"].items():
        print(
            f"{name:13} n={b['count']:2}  "
            f"accuracy {b['accuracy_min']:.2f}-{b['accuracy_max']:.2f}"
        )
    for r in meta["removed"]:
        print(f"removed {r['id']}: {r['reason']}")
    for e in result["emails"]:
        for note in e["annotation_notes"]:
            print(f"note {e['id']}: {note}")


if __name__ == "__main__":
    main()
