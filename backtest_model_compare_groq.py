"""
Compare Groq models on penalty-taker prediction across ALL matches in the dataset,
and write an Excel file with match details, model, and percentages.

Runs on YOUR machine. Set your Groq key in this terminal first:
    $env:GROQ_API_KEY="gsk_...your-groq-key..."     (PowerShell)
    python backtest_model_compare_groq.py

NOTE: ~72 matches x 2 models x several calls = many requests. Groq free tier has
rate limits, so there is a small delay between calls. Trim MODELS / set LIMIT to
test quickly first.
"""
import os, time
# Force Groq in THIS process (Groq is chosen over OpenAI; clearing Anthropic
# ensures it isn't preferred). Doesn't change your real environment.
os.environ.pop("ANTHROPIC_API_KEY", None)

import penalty_app_server as app
import llm_insights

# label -> exact Groq model id. These two returned clean output on your account.
MODELS = {
    "gpt-oss-20b":  "openai/gpt-oss-20b",
    "gpt-oss-120b": "openai/gpt-oss-120b",
}
LIMIT = 200                       # effectively all matches
OUT_XLSX = "model_comparison_groq.xlsx"
OUT_CSV  = "model_comparison_groq.csv"
DELAY = 0.6                       # seconds between calls (respect Groq rate limits)

def collect():                    # ALL matches, deduped
    seen, out = set(), []
    for m in app.db_list_matches():
        mid = m["match_id"]
        if mid in seen:
            continue
        seen.add(mid); out.append(m)
    return out

def run_one(mid, model_id):
    os.environ["GROQ_MODEL"] = model_id            # _provider() reads this each call
    commentary = app.db_commentary_0_120(mid)
    outcomes = app.db_actual_outcomes(mid)
    if not commentary or not outcomes:
        return None, None, 0
    try:
        d = app.analyze_penalty(commentary, db_outcomes=outcomes, pen_model="llm",
                                force_players=list(outcomes.keys()))
        ev = d["evaluation"]
        time.sleep(DELAY)
        return ev.get("reco_rate"), ev.get("accuracy"), ev.get("reco_total") or 0
    except Exception as e:
        print("   ERROR", type(e).__name__, str(e)[:80])
        time.sleep(DELAY)
        return None, None, 0

def main():
    if not os.environ.get("GROQ_API_KEY"):
        print("No GROQ_API_KEY set in this terminal. Set it first and rerun.")
        return
    print("Provider:", llm_insights._provider()[0])   # should print 'groq'
    matches = collect()[:LIMIT]
    print("=" * 72)
    print(f"Comparing {list(MODELS)} over ALL {len(matches)} matches")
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
        print(f"OVERALL {k:14s}: {overall[k]}%")
    print("=" * 72)

    headers = (["match_id", "competition", "stage", "home", "away"]
               + [f"{k}_reco_%" for k in MODELS]
               + [f"{k}_pairwise_%" for k in MODELS])
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        wb = Workbook(); ws = wb.active; ws.title = "Groq model comparison"
        ws.append([h.replace("_", " ") for h in headers])
        for r in rows: ws.append([r.get(h) for h in headers])
        ws.append([])
        ws.append(["OVERALL ACCURACY (reco-taker)"] + [""] * 4 + [overall[k] for k in MODELS])
        sd = Side(style="thin", color="BFBFBF"); bd = Border(sd, sd, sd, sd)
        for j, _ in enumerate(headers, 1):
            c = ws.cell(1, j); c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="6A1B9A"); c.border = bd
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
