"""Day 3: score Sage Pilot's comment labels against the hand labels and summarise themes across customers.

    python src/comment_labels.py

Input: reports/evidence/sage/comments.json (Sage Pilot labelled the 44 unique comments in 3 batches, via
src/sage_client.py comments) and eval/comment_hand_labels.csv (12 hand-labelled comments).
Writes reports/data/comment_labels.csv (every comment with Sage's labels and how many customers wrote it)
and reports/data/comment_labels.json (accuracy, disagreements, weighted theme/sentiment shares).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
SENTIMENTS, THEMES = {"positive", "neutral", "negative"}, {"price", "privacy", "affinity card", "service", "other"}

labels = []
for record in json.loads((ROOT / "reports" / "evidence" / "sage" / "comments.json").read_text())["records"]:
    parsed = dict()
    for line in record["answer"].splitlines():
        m = re.match(r"\s*(\d+)\s*\|\s*([a-z ]+?)\s*\|\s*([a-z ]+?)\s*$", line.strip().lower())
        if m and m.group(2) in SENTIMENTS and m.group(3) in THEMES:
            parsed[int(m.group(1))] = (m.group(2), m.group(3))
    start = len(labels)
    for i, comment in enumerate(record["comments"], start=start + 1):
        sentiment, theme = parsed.get(i, (None, None))
        labels.append({"n": i, "comment": comment, "sage_sentiment": sentiment, "sage_theme": theme,
                       "sage_report_id": record.get("report_id")})
df = pd.DataFrame(labels)
assert df.sage_sentiment.notna().all(), f"unparsed labels: {df[df.sage_sentiment.isna()].n.tolist()}"

extract = pd.read_csv(ROOT / "outputs" / "sage_pilot" / "sh_comments.csv")
df = df.merge(extract, on="comment", how="left")
assert len(df) == 44 and df.customers.sum() == 4295, "comments do not reconcile to the 4,295 non-empty comments (DQ-10)"

hand = pd.read_csv(ROOT / "eval" / "comment_hand_labels.csv").rename(columns={"COMMENTS": "comment"})
hand["key"] = hand.comment.str.strip()
df["key"] = df.comment.str.strip()
scored = hand.merge(df, on="key", how="left", suffixes=("_hand", ""))
assert scored.sage_sentiment.notna().all(), "a hand-labelled comment was not found among Sage's labels"
scored["sentiment_ok"] = scored.sentiment == scored.sage_sentiment
scored["theme_ok"] = scored.theme == scored.sage_theme
disagreements = scored.loc[~(scored.sentiment_ok & scored.theme_ok),
                           ["comment_hand", "sentiment", "sage_sentiment", "theme", "sage_theme"]]

weighted = lambda col: (df.groupby(col).customers.sum() / df.customers.sum() * 100).round(1).to_dict()  # noqa: E731
result = {
    "comments_labelled": len(df), "customers_with_comments": int(df.customers.sum()),
    "hand_labels": len(scored),
    "sentiment_accuracy": float(scored.sentiment_ok.mean()), "theme_accuracy": float(scored.theme_ok.mean()),
    "both_correct": float((scored.sentiment_ok & scored.theme_ok).mean()),
    "disagreements": disagreements.rename(columns={"comment_hand": "comment"}).to_dict("records"),
    "sentiment_share_of_customers_pct": weighted("sage_sentiment"),
    "theme_share_of_customers_pct": weighted("sage_theme"),
    "negative_by_theme_pct_of_customers": (df[df.sage_sentiment == "negative"].groupby("sage_theme").customers.sum()
                                           / df.customers.sum() * 100).round(1).to_dict(),
    "sage_seconds_total": round(sum(r["seconds"] for r in json.loads(
        (ROOT / "reports" / "evidence" / "sage" / "comments.json").read_text())["records"]), 1),
}
df.drop(columns="key").to_csv(ROOT / "reports" / "data" / "comment_labels.csv", index=False)
(ROOT / "reports" / "data" / "comment_labels.json").write_text(json.dumps(result, indent=2) + "\n")

print(f"sentiment {result['sentiment_accuracy']:.0%} · theme {result['theme_accuracy']:.0%} · both {result['both_correct']:.0%} "
      f"on {len(scored)} hand labels")
for d in result["disagreements"]:
    print(f"  hand {d['sentiment']}/{d['theme']} vs Sage {d['sage_sentiment']}/{d['sage_theme']}: {d['comment'][:90]}")
print("sentiment share of customers %", result["sentiment_share_of_customers_pct"])
print("theme share of customers %", result["theme_share_of_customers_pct"])
print("negative by theme %", result["negative_by_theme_pct_of_customers"])
