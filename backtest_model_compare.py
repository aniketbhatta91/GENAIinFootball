"""
Compare Claude Opus / Sonnet / Haiku on penalty-taker prediction, across
FIFA World Cup, UEFA Euro and AFC Asian Cup matches, and write an Excel file.

For every match and every model it records:
  - reco %     = recommended-taker conversion (the main prediction accuracy)
  - pairwise % = scorers-ranked-above-missers (secondary, noisy)

Runs on YOUR machine. Set your Anthropic key in this terminal first:
    $env:ANTHROPIC_API_KEY="sk-ant-..."      (PowerShell)
    python backtest_model_compare.py

NOTE: this makes a lot of API calls (3 models x ~54 matches). It can take
20-40 minutes and will incur cost — Opus especially. Trim MODELS or set LIMIT
to test quickly first.
"""
import os, csv
import penalty_app_server as app
import llm_insights

# label -> exact model id
MODELS = {
    "Opus":   "claude-opus-5",
    "Sonnet": "claude-sonnet-5",
    "Haiku":  "claude-haiku-4-5-20251001",
}
LIMIT = 100          # cap on matches (set small, e.g. 5, for a quick test)
OUT_XLSX = "model_comparison.xlsx"
OUT_CSV  = "model_comparison.csv"

def include(comp):
    comp = (comp or "")
    return (comp.startswith("FIFA World Cup")
            or comp.startswith("UEFA Euro")
            or comp.startswith("AFC Asian Cup"))

def collect():
    seen, out = set(), []
    for m in app.db_list_matches():
        mid = m["match_id"]
        if mid in seen or not include(m.get("competition")):
            continue
        seen.add(mid); out.append(m)
    return out

def run_one(mid, model_id):
    """Return (reco_rate, pairwise) for one match with one model, or (None, None)."""
    os.environ["ANTHROPIC_MODEL"] = model_id        # _provider() reads this each call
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
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("No ANTHROPIC_API_KEY set in this terminal. Set it first and rerun.")
        return
    matches = collect()[:LIMIT]
    print("=" * 72)
    print(f"Comparing {list(MODELS)} over {len(matches)} matches "
          "(World Cup + Euro + Asian Cup)")
    print("=" * 72)

    rows = []                       # one dict per match
    # running totals for overall accuracy per model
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
            # weight overall by number of recommended takers (approx)
            if reco is not None and reco_total:
                tot_scored[label] += round(reco * reco_total / 100.0)
                tot_total[label]  += reco_total
            line += f"  {label}={reco}%"
        rows.append(row)
        print(line)

    # overall per-model accuracy
    overall = {k: (round(100 * tot_scored[k] / tot_total[k]) if tot_total[k] else None)
               for k in MODELS}
    print("=" * 72)
    for k in MODELS:
        print(f"OVERALL {k:7s}: {overall[k]}%")
    print("=" * 72)

    headers = (["match_id", "competition", "stage", "home", "away"]
               + [f"{k}_reco_%" for k in MODELS]
               + [f"{k}_pairwise_%" for k in MODELS])

    # ---- write Excel (falls back to CSV if openpyxl is missing) ----
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        wb = Workbook(); ws = wb.active; ws.title = "Model comparison"
        ws.append([h.replace("_", " ") for h in headers])
        for r in rows:
            ws.append([r.get(h) for h in headers])
        ws.append([])
        ws.append(["OVERALL ACCURACY (reco-taker)"] + [""] * 4
                  + [overall[k] for k in MODELS] + [""] * len(MODELS))
        # styling
        sd = Side(style="thin", color="BFBFBF"); bd = Border(sd, sd, sd, sd)
        for j, _ in enumerate(headers, 1):
            c = ws.cell(1, j); c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2E5E8C"); c.border = bd
            c.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = 16
        ws.column_dimensions["A"].width = 22; ws.column_dimensions["B"].width = 22
        ws.freeze_panes = "A2"
        wb.save(OUT_XLSX)
        print("Saved", OUT_XLSX)
    except ImportError:
        print("openpyxl not installed -> writing CSV instead. For Excel: pip install openpyxl")
        with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(headers)
            for r in rows: w.writerow([r.get(h) for h in headers])
            w.writerow([]); w.writerow(["OVERALL reco accuracy"] + ["", "", "", ""]
                                       + [overall[k] for k in MODELS])
        print("Saved", OUT_CSV)

if __name__ == "__main__":
    main()
