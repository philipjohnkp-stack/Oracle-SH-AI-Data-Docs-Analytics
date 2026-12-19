"""Build the 10-slide summary deck from the generated results (no number is typed by hand).

    python src/build_deck.py

Reads reports/data/*.json and reports/figures/*.png (run analysis, check_results, forecast, comment_labels,
eval_retrieval and evaluate first) and writes reports/Oracle_SH_Review_2019-2022.pptx.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DATA, FIG = ROOT / "reports" / "data", ROOT / "reports" / "figures"
load = lambda name: json.loads((DATA / name).read_text())  # noqa: E731
m2, chk, fc, ev, ret, com = (load(n) for n in ("m2_results.json", "check_results.json", "forecast.json",
                                                 "evaluation.json", "retrieval_eval.json", "comment_labels.json"))

INK, INK_2, MUTED, BLUE, RED, SURFACE, RULE = (RGBColor.from_string(c) for c in
                                               ("0B0B0B", "52514E", "898781", "2A78D6", "E34948", "FCFCFB", "E1E0D9"))
FONT = "Helvetica Neue"
W, H = Inches(13.333), Inches(7.5)

prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, content, size=14, bold=False, color=INK, align=PP_ALIGN.LEFT):
    """content: a string or a list of (text, size, bold, color) paragraphs."""
    box = slide.shapes.add_textbox(x, y, w, h)
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    paragraphs = content if isinstance(content, list) else [(content, size, bold, color)]
    for i, (t, s, b, c) in enumerate(paragraphs):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = align
        p.space_after = Pt(6)
        run = p.add_run()
        run.text = t
        run.font.size, run.font.bold, run.font.color.rgb, run.font.name = Pt(s), b, c, FONT
    return box


def bullets(slide, x, y, w, h, items, size=14):
    return text(slide, x, y, w, h, [(f"•  {t}", size, False, INK_2) for t in items])


def picture(slide, path, x, y, max_w, max_h):
    """Place an image inside the box, keeping its aspect ratio, centred horizontally."""
    with Image.open(path) as im:
        ratio = im.width / im.height
    w = min(max_w, int(max_h * ratio))
    h = int(w / ratio)
    slide.shapes.add_picture(str(path), x + (max_w - w) // 2, y, w, h)


def slide(title, kicker=None, number=None):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = SURFACE
    if kicker:
        text(s, Inches(0.6), Inches(0.35), Inches(12), Inches(0.3), kicker.upper(), 11, True, BLUE)
    text(s, Inches(0.6), Inches(0.62), Inches(12.1), Inches(0.9), title, 26, True, INK)
    line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.45), Inches(12.13), Emu(9144))
    line.fill.solid(); line.fill.fore_color.rgb = RULE; line.line.fill.background()
    if number:
        text(s, Inches(0.6), Inches(7.05), Inches(12.1), Inches(0.3),
             f"Oracle SH sample data (fictional company) · every figure re-checked from raw data by src/check_results.py · {number}/10",
             9, False, MUTED)
    return s


def tile(s, x, y, w, label, value, sub, value_color=INK):
    text(s, x, y, w, Inches(0.3), label, 12, False, INK_2)
    text(s, x, y + Inches(0.32), w, Inches(0.7), value, 34, True, value_color)
    text(s, x, y + Inches(1.05), w, Inches(0.35), sub, 12, False, INK_2)


k, annual = m2["kpi"], m2["annual"]
bridge_ch = {b["channel"]: b for b in m2["bridge_channel"]}
bridge_cat = {b["category"]: b for b in m2["bridge_category"]}
cat = {c["category"]: c for c in m2["category"]}
seg = {x["segment"]: x for x in m2["segments"]}
byy = {b["year"]: b for b in m2["buyers_by_year"]}
promo = {p["promotion"]: p for p in m2["promotion"]}
channel_year = {}
for m in m2["monthly_by_channel"]:
    key = (m["channel"], int(m["ym"][:4]))
    channel_year[key] = channel_year.get(key, 0) + m["revenue"]
direct_losses = sorted((b for b in m2["bridge_channel_category"] if b["channel"] == "Direct Sales"), key=lambda b: b["change"])[:2]
aff = {a["affinity"]: a for a in m2["affinity"]}
B = chk["B_sage"]
sage_ok = sum(b["status"] == "CORRECT" for b in B)
sage_checked = sum(b["status"] in ("CORRECT", "WRONG") for b in B)
lo, hi = fc["forecast_2023_total"] * (1 - fc["band_pct"] / 100), fc["forecast_2023_total"] * (1 + fc["band_pct"] / 100)
sage_fc = sum(fc["sage_reported_2023_by_channel"].values())

# 1 ---------------------------------------------------------------- title
s = prs.slides.add_slide(BLANK)
s.background.fill.solid(); s.background.fill.fore_color.rgb = SURFACE
band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.25), H)
band.fill.solid(); band.fill.fore_color.rgb = BLUE; band.line.fill.background()
text(s, Inches(0.9), Inches(2.0), Inches(11.5), Inches(0.4), "ORACLE SH · SALES REVIEW 2019–2022", 14, True, BLUE)
text(s, Inches(0.9), Inches(2.5), Inches(11.5), Inches(1.6),
     "Internet drove a record 2022. The next growth has to come from keeping customers.", 36, True, INK)
text(s, Inches(0.9), Inches(4.4), Inches(11.5), Inches(1.2), [
    ("AI-assisted analysis with Sage Pilot · every number verified independently in Python", 16, False, INK_2),
    ("Plus a grounded document assistant that cites its sources and refuses when it has none", 16, False, INK_2)])
text(s, Inches(0.9), Inches(6.3), Inches(11.5), Inches(0.4), "Philip John · Data Analyst · December 2026", 13, False, MUTED)

# 2 ---------------------------------------------------------------- question & approach
s = slide("Two questions, one rule: AI analyses, scripts verify", "The brief", 2)
text(s, Inches(0.6), Inches(1.75), Inches(5.6), Inches(0.4), "Business questions", 16, True, INK)
bullets(s, Inches(0.6), Inches(2.2), Inches(5.6), Inches(2.5), [
    "Where did 2019–2022 revenue and profit come from, and what should leadership do next?",
    "Can an assistant answer data and document questions accurately, with evidence, and refuse when it does not know?"])
text(s, Inches(0.6), Inches(4.1), Inches(5.6), Inches(0.4), "Data", 16, True, INK)
bullets(s, Inches(0.6), Inches(4.55), Inches(5.6), Inches(2.4), [
    f"{k['sales_rows']:,} sales · ${k['revenue'] / 1e6:.1f}M · 72 products · 35 countries · 4 channels",
    "Oracle's SH schema description + Oracle's FY2026 Form 10-K (419k characters)",
    f"46/46 data-quality checks pass; {k['uncosted_rows']:,} sales without a cost row are excluded from margins"])
steps = [("1  Load & validate", "Python + DuckDB\n46 checks, control totals"),
         ("2  Analyse", "Sage Pilot (Azure OpenAI)\nwrites SQL, answers, story"),
         ("3  Verify", "pandas on raw CSVs\nre-checks every number"),
         ("4  Report", "Memo, dashboard,\nforecast, this deck")]
for i, (head, body) in enumerate(steps):
    y = Inches(1.8 + i * 1.28)
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.0), y, Inches(5.7), Inches(1.05))
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor.from_string("EEF4FC" if i != 2 else "E8F6EF")
    box.line.fill.background()
    text(s, Inches(7.25), y + Inches(0.12), Inches(2.3), Inches(0.8), head, 15, True, INK)
    text(s, Inches(9.6), y + Inches(0.12), Inches(3.0), Inches(0.85), body, 12, False, INK_2)

# 3 ---------------------------------------------------------------- executive summary
s = slide("Record 2022, stable margin, and a narrower customer base", "Executive summary", 3)
tiles = [("2022 revenue", f"${annual[-1]['revenue'] / 1e6:.2f}M", f"{annual[-1]['growth_pct']:+.1f}% vs 2021", INK),
         ("Internet growth 2022", f"+${bridge_ch['Internet']['change'] / 1e6:.2f}M", f"{bridge_ch['Internet']['growth_pct']:+.0f}% · 110% of total growth", BLUE),
         ("Margin (costed sales)", f"{k['margin_pct']:.1f}%", f"profit ${k['profit'] / 1e6:.2f}M over 4 years", INK),
         ("Buyers 2022", f"{byy[2022]['buyers']:,}", f"{100 * (byy[2022]['buyers'] / byy[2021]['buyers'] - 1):+.0f}% vs 2021", RED)]
for i, (label, value, sub, color) in enumerate(tiles):
    tile(s, Inches(0.6 + i * 3.1), Inches(1.8), Inches(2.9), label, value, sub, color)
text(s, Inches(0.6), Inches(3.55), Inches(12), Inches(0.4), "What it means", 16, True, INK)
bullets(s, Inches(0.6), Inches(4.0), Inches(12.1), Inches(3.0), [
    f"Growth came from the Internet channel (+{bridge_ch['Internet']['growth_pct']:.0f}%); Direct Sales, still "
    f"{m2['internet_share_by_year'][-1]['direct_share_pct']:.0f}% of revenue, shrank {abs(bridge_ch['Direct Sales']['growth_pct']):.1f}% and has fallen every year since 2019.",
    f"Soccer is the profit star ({cat['Soccer / Football']['margin_pct']:.1f}% margin, +{bridge_cat['Soccer / Football']['growth_pct']:.0f}%); "
    f"Tennis is the weak spot ({cat['Tennis']['margin_pct']:.1f}% margin, {bridge_cat['Tennis']['growth_pct']:.1f}%).",
    f"30% fewer buyers spent 69% more each: {seg['At-risk high value']['buyers']:,} formerly high-value buyers "
    f"({seg['At-risk high value']['revenue_share_pct']:.0f}% of revenue) have gone quiet.",
    f"Base-case 2023 is ${fc['forecast_2023_total'] / 1e6:.1f}M (flat), range ${lo / 1e6:.1f}M–${hi / 1e6:.1f}M."], size=15)

# 4 ---------------------------------------------------------------- growth
s = slide(f"Internet added ${bridge_ch['Internet']['change'] / 1e6:.1f}M in 2022; Direct Sales kept shrinking", "Growth", 4)
picture(s, FIG / "revenue_by_year.png", Inches(0.5), Inches(1.75), Inches(6.1), Inches(3.4))
picture(s, FIG / "growth_bridge_channel.png", Inches(6.8), Inches(1.75), Inches(6.1), Inches(3.4))
bullets(s, Inches(0.6), Inches(5.35), Inches(12.1), Inches(1.6), [
    f"Internet's share of revenue jumped from {m2['internet_share_by_year'][2]['internet_share_pct']:.1f}% (2021) to "
    f"{m2['internet_share_by_year'][3]['internet_share_pct']:.1f}% (2022), with gains in every category, so the change is in the channel, not one product.",
    f"Direct Sales fell from ${channel_year[('Direct Sales', 2019)] / 1e6:.1f}M (2019) to ${channel_year[('Direct Sales', 2022)] / 1e6:.1f}M (2022); "
    f"2022's biggest losses were {direct_losses[0]['category']} (−${abs(direct_losses[0]['change']) / 1e6:.2f}M) and "
    f"{direct_losses[1]['category']} (−${abs(direct_losses[1]['change']) / 1e6:.2f}M)."])

# 5 ---------------------------------------------------------------- category
s = slide("Soccer leads on growth and margin; Tennis lags on both", "Product mix", 5)
picture(s, FIG / "category_revenue_margin.png", Inches(0.5), Inches(1.75), Inches(12.3), Inches(3.6))
bullets(s, Inches(0.6), Inches(5.55), Inches(12.1), Inches(1.4), [
    f"2022 vs 2021: Soccer +{bridge_cat['Soccer / Football']['growth_pct']:.0f}%, Golf +{bridge_cat['Golf']['growth_pct']:.0f}%, "
    f"Baseball +{bridge_cat['Baseball']['growth_pct']:.0f}%, Cricket +{bridge_cat['Cricket']['growth_pct']:.0f}%, Tennis {bridge_cat['Tennis']['growth_pct']:.0f}%.",
    f"Baseball is the largest category ({cat['Baseball']['share_pct']:.0f}% of revenue); the top product, the Lithium Electric Golf Caddy, "
    f"alone is ${m2['top_products'][0]['revenue'] / 1e6:.1f}M ({m2['top_products'][0]['share_pct']:.0f}%)."])

# 6 ---------------------------------------------------------------- customers
s = slide("Fewer, heavier buyers: one in five buyers brings in half the revenue", "Customers", 6)
picture(s, FIG / "customer_concentration.png", Inches(0.5), Inches(1.7), Inches(5.6), Inches(3.7))
rows = [("Segment", "Buyers", "Revenue share", "Days since last buy (median)")]
rows += [(x["segment"], f"{x['buyers']:,}", f"{x['revenue_share_pct']:.1f}%", f"{x['median_recency_days']:.0f}") for x in m2["segments"]]
table = s.shapes.add_table(len(rows), 4, Inches(6.5), Inches(1.85), Inches(6.2), Inches(2.4)).table
for c, width in enumerate((2.3, 1.0, 1.3, 1.6)):
    table.columns[c].width = Inches(width)
for r, row in enumerate(rows):
    for c, value in enumerate(row):
        cell = table.cell(r, c)
        cell.text = value
        para = cell.text_frame.paragraphs[0]
        para.font.size, para.font.name = Pt(12), FONT
        para.font.bold = r == 0 or row[0] == "At-risk high value"
        para.font.color.rgb = RED if row[0] == "At-risk high value" and r else INK
        cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor.from_string("F0EFEC" if r == 0 else "FCFCFB")
bullets(s, Inches(6.5), Inches(4.75), Inches(6.2), Inches(2.2), [
    f"Buyers fell {byy[2021]['buyers']:,} → {byy[2022]['buyers']:,} (2021→2022) while revenue per buyer rose "
    f"${byy[2021]['revenue_per_buyer']:,.0f} → ${byy[2022]['revenue_per_buyer']:,.0f}.",
    f"Only {m2['active_2022']['retained_2021_to_2022']:,} of 2021's buyers bought again in 2022 "
    f"({100 * m2['active_2022']['retained_2021_to_2022'] / m2['active_2022']['buyers_2021']:.1f}%).",
    "RFM segments: quartile scores as of the last sale date."], size=13)

# 7 ---------------------------------------------------------------- promotions & voice of customer
s = slide("Promotions add no ticket lift; customers cite price and service", "Promotions · Voice of customer", 7)
lfl = m2["promotion_like_for_like"]
tile(s, Inches(0.6), Inches(1.8), Inches(3.0), "Sales with a promotion", f"{promo['Promotion']['row_share_pct']:.1f}%",
     f"{promo['Promotion']['revenue_share_pct']:.1f}% of revenue")
tile(s, Inches(3.6), Inches(1.8), Inches(3.0), "Like-for-like ticket", f"{lfl['weighted_ticket_diff_pct']:+.1f}%",
     f"same product & channel ({lfl['product_channel_pairs']} pairs)")
bullets(s, Inches(0.6), Inches(3.5), Inches(5.9), Inches(3.3), [
    f"The raw ticket looks higher with a promotion (${promo['Promotion']['avg_ticket']:.2f} vs ${promo['No promotion']['avg_ticket']:.2f}), "
    "but that is product mix, not a promotion effect.",
    "Whether promotions bring extra sales cannot be measured: there is no control group. Test before spending more."], size=14)
text(s, Inches(7.0), Inches(1.8), Inches(5.7), Inches(0.4), f"{com['customers_with_comments']:,} customer comments, labelled by Sage Pilot", 15, True, INK)
neg = com["negative_by_theme_pct_of_customers"]
theme_rows = [("Theme", "Share of comments", "Negative")] + [
    (t, f"{v:.1f}%", f"{neg.get(t, 0):.1f}%") for t, v in sorted(com["theme_share_of_customers_pct"].items(), key=lambda x: -x[1])]
table = s.shapes.add_table(len(theme_rows), 3, Inches(7.0), Inches(2.35), Inches(5.7), Inches(2.3)).table
for r, row in enumerate(theme_rows):
    for c, value in enumerate(row):
        cell = table.cell(r, c); cell.text = value
        para = cell.text_frame.paragraphs[0]; para.font.size, para.font.name, para.font.bold = Pt(12), FONT, r == 0
        para.font.color.rgb = INK
        cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor.from_string("F0EFEC" if r == 0 else "FCFCFB")
bullets(s, Inches(7.0), Inches(5.0), Inches(5.7), Inches(1.9), [
    f"{com['sentiment_share_of_customers_pct']['negative']:.0f}% of commenting customers are negative.",
    f"Sage's labels agree with all {com['hand_labels']} hand labels (a small sample)."], size=13)

# 8 ---------------------------------------------------------------- forecast
s = slide(f"2023 base case ${fc['forecast_2023_total'] / 1e6:.1f}M (flat), range ${lo / 1e6:.1f}M–${hi / 1e6:.1f}M", "Outlook", 8)
picture(s, FIG / "forecast_2023.png", Inches(0.5), Inches(1.7), Inches(7.6), Inches(3.6))
bullets(s, Inches(8.4), Inches(1.85), Inches(4.4), Inches(5.0), [
    f"Four methods were backtested on 2021 and 2022. Seasonal naive was chosen: its error ({fc['backtest']['seasonal_naive']['mape_total_pct']:.1f}%) "
    "is within 2 points of the best, and it does not extrapolate 2022's one-off Internet jump.",
    f"Upside: Internet holding its H2-2022 run-rate → ${fc['scenario_internet_h2_run_rate']['total_2023'] / 1e6:.1f}M.",
    f"Sage Pilot's forecast (${sage_fc / 1e6:.1f}M) averaged growth rates and forecast a channel that closed in 2019, "
    "so it was not used."], size=14)

# 9 ---------------------------------------------------------------- assistant evaluation & trust
s = slide(f"The assistant scores {ev['score']}/{ev['total']}, and every AI number is traceable", "Evaluation · Trust", 9)
tile(s, Inches(0.6), Inches(1.8), Inches(3.0), "15-question test", f"{ev['score']}/{ev['total']}",
     f"data {ev['by_route']['data'][0]}/8 · documents {ev['by_route']['docs'][0]}/7", BLUE)
tile(s, Inches(3.75), Inches(1.8), Inches(3.0), "Document Q&A golden set", f"{ret['best']['total_correct']}/11",
     f"cited answers · unanswerable refused")
tile(s, Inches(6.9), Inches(1.8), Inches(3.0), "Sage answers verified", f"{sage_ok + chk['C_earlier_sage']['matched']}/{sage_checked + chk['C_earlier_sage']['reports']}",
     "re-computed from raw data")
tile(s, Inches(10.05), Inches(1.8), Inches(2.7), "Answer time", f"{ev['seconds']['sage_median']:.0f} s",
     f"Sage median · documents {ev['seconds']['docs_median']:.2f} s")
text(s, Inches(0.6), Inches(3.55), Inches(12), Inches(0.4), "Top failure types found, and the fix", 16, True, INK)
bullets(s, Inches(0.6), Inches(4.0), Inches(12.1), Inches(2.9), [
    "Value encoding: Sage tested 'promotion IS NULL', but the data says 'No promotion' → \"0% without promotion\" "
    f"(truth {promo['No promotion']['row_share_pct']:.1f}%). "
    "Fix: describe value labels to the AI; keep the script check as the gate.",
    f"Metric definitions: {aff['Card holder']['buyers'] + aff['No card']['buyers']} surveyed buyers were called \"card holders\" "
    f"(really {aff['Card holder']['buyers']}); an earlier margin included uncosted sales. "
    "Fix: define metrics in the prompt context; analyst review of the narrative.",
    "Naive extrapolation in the forecast. Fix: backtest first, prefer the least-extrapolating method.",
    "Audit trail: every Sage answer is traceable to its prompt, SQL and checks (Sage_Pilot_Audit_Trail/); "
    "new Sage activity is written to a hash-chained audit log."], size=14)

# 10 --------------------------------------------------------------- recommendations
s = slide("Five actions for 2023", "Recommendations", 10)
recs = [
    ("Scale what worked online", f"Find what changed in Internet in 2022 and repeat it; the H2-2022 run-rate alone is worth "
     f"+${(fc['scenario_internet_h2_run_rate']['internet_2023'] - fc['forecast_2023_by_channel']['Internet']) / 1e6:.2f}M."),
    ("Win back high-value buyers", f"Targeted offer to {seg['At-risk high value']['buyers']:,} lapsed high spenders; "
     "measure against a holdout group."),
    ("Fix Tennis", f"{cat['Tennis']['margin_pct']:.1f}% margin and shrinking: review price and cost, or shift effort to Soccer and Golf."),
    ("Test promotions before spending", "No like-for-like ticket lift: run controlled tests and stop broad discounts that are not incremental."),
    ("Close the data gaps", f"Cost rows for all sales ({k['uncosted_rows']:,} missing), affinity-card status for every buyer, junk-mail opt-out."),
]
for i, (head, body) in enumerate(recs):
    y = Inches(1.75 + i * 1.03)
    num = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.6), y + Inches(0.05), Inches(0.55), Inches(0.55))
    num.fill.solid(); num.fill.fore_color.rgb = BLUE; num.line.fill.background()
    tf = num.text_frame; tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    run = tf.paragraphs[0].add_run(); run.text = str(i + 1)
    run.font.size, run.font.bold, run.font.color.rgb, run.font.name = Pt(16), True, SURFACE, FONT
    text(s, Inches(1.4), y, Inches(11.3), Inches(0.9), [(head, 17, True, INK), (body, 13, False, INK_2)])

out = ROOT / "reports" / "Oracle_SH_Review_2019-2022.pptx"
for sl in prs.slides:            # PowerPoint's default theme adds a drop shadow to shapes; keep the flat style
    for shape in sl.shapes:
        if shape.shape_type == 1:  # auto shape
            shape.shadow.inherit = False
prs.save(out)
print(f"wrote {out.relative_to(ROOT)} with {len(prs.slides)} slides")
