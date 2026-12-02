"""
Compare OpenAI GPT models on penalty-taker prediction for the REST of the matches
(everything EXCEPT FIFA World Cup, UEFA Euro and AFC Asian Cup) — i.e. Copa America,
AFCON, Champions League / European Cup, domestic cups, Olympics, Women's World Cup.
Writes an Excel file with match details, model, and percentages.

Runs on YOUR machine. Set your OpenAI key in this terminal first:
    $env:OPENAI_API_KEY="sk-...your-openai-key..."     (PowerShell)
    python backtest_model_compare_gpt.py

NOTE: makes many API calls (models x ~28 matches). Expect time + cost. Trim MODELS
or set LIMIT small for a quick test first.
"""
import os
# Force the OpenAI provider in THIS process (doesn't change your real env),
# so GPT is used even if a Claude/Groq key is also set in the terminal.
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.pop("GROQ_API_KEY", None)

import penalty_app_server as app
import llm_insights

# label -> exact OpenAI model id. Edit to whatever your account supports.
MODELS = {
    "GPT-4o":      "gpt-4o",
    "GPT-4o-mini": "gpt-4o-mini",
}
LIMIT = 100
OUT_XLSX = "model_comparison_gpt.xlsx"
OUT_CSV  = "model_comparison_gpt.csv"

def include(comp):
    """The REST: everything except World Cup, Euro and Asian Cup."""
    comp = (comp or "")
    if comp.startswith("FIFA World Cup"):   return False
    if comp.startswith("UEFA Euro"):        return False
    if comp.startswith("AFC Asian Cup"):    return False
    return True

def collect():
    seen, out = set(), []
    for m in app.db_list_matches():
        mid = m["match_id"]
        if mid in seen or not include(m.get("competition")):
            continue
        seen.add(mid); out.append(m)
    return out

def run_one(mid, model_id):
    os.environ["OPENAI_MODEL"] = model_id          # _provider() reads this each call
    commentary = app.db_commentary_0_120(mid)
    outcomes = app.db_actual_outcomes(mid)
    if not commentary or not outcomes:
        return None, None, 0
    try:
        d = app.analyze_penalty(commentary, db_outcomes=outcomes, pen_model="llm",
                                force_players=list(outcomes.keys()))
        ev = d["evaluation"]
        return ev.get("reco_rate"), ev.get("accuracy"), ev.get("reco_total") or 0
    except Exception as e:
        print("   ERROR", type(e).__name__, str(e)[:80])
        return None, None, 0

def main():
    if not os.environ.get("OPENAI_API_KEY"):
        print("No OPENAI_API_KEY set in this terminal. Set it first and rerun.")
        return
    print("Provider:", llm_insights._provider()[0])   # should print 'openai'
    matches = collect()[:LIMIT]
    print("=" * 72)
    print(f"Comparing {list(MODELS)} over {len(matches)} matches (non-WC / non-Euro / non-Asian)")
    print("=" * 72)

    rows = []
    tot_scored = {k: 0 for k in MODELS}
    tot_total  = {k: 0 for k in MODELS}

    for i, m in enumerate(matches, 1):
        mid = m["match_id"]
        row = {"match_id": mid, "competition": m.get("competition"),
               "stage": m.get("stage"), "home": m["home_team"], "away": m["away_team"]}
        line = f"[{i}/{len(matches)}] {m['home_team']} v {m['away_team']:<18}"
        for label, model_id in MODELS.items():
            reco, pair, reco_total = run_one(mid, model_id)
            row[f"{label}_reco_%"] = reco
            row[f"{label}_pairwise_%"] = pair
            if reco is not None and reco_total:
                tot_scored[label] += round(reco * reco_total / 100.0)
                tot_total[label]  += reco_total
            line += f"  {label}={reco}%"
        rows.append(row)
        print(line)

    overall = {k: (round(100 * tot_scored[k] / tot_total[k]) if tot_total[k] else None)
               for k in MODELS}
    print("=" * 72)
    for k in MODELS:
        print(f"OVERALL {k:12s}: {overall[k]}%")
    print("=" * 72)

    headers = (["match_id", "competition", "stage", "home", "away"]
               + [f"{k}_reco_%" for k in MODELS]
               + [f"{k}_pairwise_%" for k in MODELS])
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        wb = Workbook(); ws = wb.active; ws.title = "GPT model comparison"
        ws.append([h.replace("_", " ") for h in headers])
        for r in rows: ws.append([r.get(h) for h in headers])
        ws.append([])
        ws.append(["OVERALL ACCURACY (reco-taker)"] + [""] * 4 + [overall[k] for k in MODELS])
        sd = Side(style="thin", color="BFBFBF"); bd = Border(sd, sd, sd, sd)
        for j, _ in enumerate(headers, 1):
            c = ws.cell(1, j); c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2E7D32"); c.border = bd
            c.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = 16
        ws.column_dimensions["A"].width = 22; ws.column_dimensions["B"].width = 24
        ws.freeze_panes = "A2"
        wb.save(OUT_XLSX); print("Saved", OUT_XLSX)
    except ImportError:
        import csv
        print("openpyxl not installed -> writing CSV. For Excel: pip install openpyxl")
        with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(headers)
            for r in rows: w.writerow([r.get(h) for h in headers])
            w.writerow([]); w.writerow(["OVERALL"] + ["", "", "", ""] + [overall[k] for k in MODELS])
        print("Saved", OUT_CSV)

if __name__ == "__main__":
    main()
