"""Export Sage Pilot's own records of this project into evidence/ (read-only on Sage Pilot).

Reads the local Sage Pilot instance (studio.sqlite3, logs/app.log, Parquet dataset store) and writes:
  sage_reports.json          every saved report on an SH dataset: prompt, answer, SQL, result rows, Sage's checks
  sage_chats.json            the chat transcripts those reports belong to
  sage_datasets.json         the datasets Sage Pilot registered, with SHA-256 vs the project's extracts
  sage_app_log_extract.txt   app.log lines written by the running app (logger __main__) in the window

Usage: python evidence/scripts/export_sage_evidence.py --sage ~/ai_sql_assistant \
           --start 2026-12-16T00:00:00-05:00 --end 2026-12-18T23:59:59-05:00
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
REPO = EVIDENCE.parents[1]
EXTRACTS = REPO / "outputs" / "sage_pilot"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def local(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


parser = argparse.ArgumentParser()
parser.add_argument("--sage", type=Path, default=Path.home() / "ai_sql_assistant")
parser.add_argument("--start", default="2026-12-16T00:00:00-05:00")
parser.add_argument("--end", default="2026-12-18T23:59:59-05:00")
args = parser.parse_args()
start, end = datetime.fromisoformat(args.start).timestamp(), datetime.fromisoformat(args.end).timestamp()

db = sqlite3.connect(f"file:{args.sage / 'instance' / 'studio.sqlite3'}?mode=ro", uri=True)

# Datasets: only those whose label is an SH extract, matched to the project file by hash.
datasets = []
for dataset_id, label, info, created in db.execute(
        "SELECT id, label, info, created FROM parquet_datasets WHERE label LIKE 'sh\\_%' ESCAPE '\\' ORDER BY created"):
    stored = args.sage / "instance" / "parquet" / "datasets" / dataset_id / "data" / "part-00000.parquet"
    project = EXTRACTS / f"{label}.parquet"
    stored_hash = sha256(stored) if stored.exists() else None
    project_hash = sha256(project) if project.exists() else None
    datasets.append({
        "dataset_id": dataset_id, "label": label, "registered_local": local(created), "info": json.loads(info),
        "sage_copy_sha256": stored_hash, "project_file": str(project.relative_to(REPO)),
        "project_file_sha256": project_hash, "identical": stored_hash is not None and stored_hash == project_hash,
    })
sh_ids = {d["dataset_id"] for d in datasets}

# Chats bound to an SH dataset (source = parquet:<dataset id>:<sheet>) within the window.
chats = []
for chat_id, messages, updated, source in db.execute("SELECT id, messages, updated, source FROM chats ORDER BY updated"):
    if source.startswith("parquet:") and source.split(":")[1] in sh_ids and start <= updated <= end:
        chats.append({"chat_id": chat_id, "source": source, "last_updated_local": local(updated),
                      "messages": json.loads(messages)})
chat_ids = {c["chat_id"] for c in chats}

reports = []
for report_id, chat_id, document, reviewed, created in db.execute(
        "SELECT id, chat_id, document, reviewed, created FROM reports ORDER BY created"):
    if chat_id in chat_ids:
        reports.append({"report_id": report_id, "chat_id": chat_id, "created_local": local(created),
                        "reviewed_flag": reviewed, "document": json.loads(document)})

# Log lines from the running app only; test runs log under other logger names. Rotation renames app.log to
# app.log.1, .2 ..., so read every rotated file, oldest first.
log_lines = []
rotated = sorted((args.sage / "logs").glob("app.log*"),
                 key=lambda p: -int(p.suffix[1:]) if p.suffix[1:].isdigit() else 0)
for path in rotated:
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            stamp = datetime.strptime(line[:24], "%Y-%m-%dT%H:%M:%S%z").timestamp()
        except ValueError:
            continue
        if start <= stamp <= end and " __main__: " in line:
            log_lines.append(line)

(EVIDENCE / "sage_datasets.json").write_text(json.dumps(datasets, indent=2) + "\n")
(EVIDENCE / "sage_chats.json").write_text(json.dumps(chats, indent=2, ensure_ascii=False) + "\n")
(EVIDENCE / "sage_reports.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n")
(EVIDENCE / "sage_app_log_extract.txt").write_text("\n".join(log_lines) + "\n")
print(f"datasets={len(datasets)} identical={sum(d['identical'] for d in datasets)} "
      f"chats={len(chats)} reports={len(reports)} log_lines={len(log_lines)}")
