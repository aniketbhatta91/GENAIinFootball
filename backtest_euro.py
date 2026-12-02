"""
Prediction backtest for EURO matches only (UEFA European Championship).

Runs on YOUR machine (needs a key set in this terminal for MODEL='llm').
For each Euro match it feeds the 0-120 min commentary to the model, compares the
prediction against the held-back shootout, and reports aggregate accuracy.

Run in the VS Code terminal:
    python backtest_euro.py
Change MODEL below to 'offline' or 'roberta' to compare.

To backtest a DIFFERENT competition, change the include() filter at the top:
  - Euros only (this file):            comp.startswith("UEFA Euro")
  - World Cup only:                    comp.startswith("FIFA World Cup")
  - Champions League only:             "Champions League" in comp or "European Cup" in comp
  - Copa America only:                 "Copa America" in comp
"""
import csv, time
import penalty_app_server as app
import llm_insights

MODEL = "llm"          # "llm" | "offline" | "roberta"
LIMIT = 50

def include(comp):
    comp = (comp or "")
    return comp.startswith("UEFA Euro")          # <-- the only line to change per competition

def collect():
    seen, out = set(), []
    for m in app.db_list_matches():              # DB + embedded, deduped
        mid = m["match_id"]
        if mid in seen or not include(m.get("competition")):
            continue
        seen.add(mid); out.append(m)
    return out

def main():
    prov = llm_insights._provider()[0]
    print("=" * 70)
    print("Penalty prediction backtest  —  EURO matches only")
    print("Provider:", prov or "NONE", "| model:", MODEL)
    if MODEL == "llm" and not prov:
        print("\nNo LLM key in this terminal -> would fall back to offline. Set a key and rerun.")
        return
    matches = collect()[:LIMIT]
    print(f"Euro matches selected: {len(matches)}")
    print("=" * 70)

    tot_reco_scored = tot_reco = 0
    tot_correct = tot_pairs = 0.0
    rows = []
    for i, m in enumerate(matches, 1):
        mid = m["match_id"]
        commentary = app.db_commentary_0_120(mid)
        outcomes = app.db_actual_outcomes(mid)
        if not commentary or not outcomes:
            print(f"[{i}/{len(matches)}] {mid}: skipped (no data)"); continue
        try:
            d = app.analyze_penalty(commentary, db_outcomes=outcomes, pen_model=MODEL,
                                    force_players=list(outcomes.keys()))
        except Exception as e:
            print(f"[{i}/{len(matches)}] {mid}: ERROR {type(e).__name__}: {e}"); continue
        ev = d["evaluation"]
        tot_reco_scored += ev.get("reco_scored") or 0
        tot_reco       += ev.get("reco_total") or 0
        tot_correct    += ev.get("correct") or 0
        tot_pairs      += ev.get("pairs") or 0
        rows.append([mid, m.get("competition"), m["home_team"], m["away_team"],
                     ev.get("reco_rate"), ev.get("accuracy"), ev.get("n_with_outcome")])
        print(f"[{i}/{len(matches)}] {m['home_team']} v {m['away_team']:<16} "
              f"reco-conv={ev.get('reco_rate')}%  pairwise={ev.get('accuracy')}%")
        time.sleep(0.3)

    print("=" * 70)
    reco_acc = round(100 * tot_reco_scored / tot_reco) if tot_reco else None
    pair_acc = round(100 * tot_correct / tot_pairs) if tot_pairs else None
    print(f"MATCHES SCORED            : {len(rows)}")
    print(f"RECOMMENDED-TAKER ACCURACY : {reco_acc}%  ({tot_reco_scored}/{tot_reco} recommended takers actually scored)")
    print(f"PAIRWISE RANK ACCURACY     : {pair_acc}%  (noisy by nature)")
    print("=" * 70)

    with open("backtest_euro_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["match_id", "competition", "home", "away",
                    "reco_conversion_%", "pairwise_%", "n_with_outcome"])
        w.writerows(rows)
        w.writerow([]); w.writerow(["OVERALL reco-taker accuracy", reco_acc])
        w.writerow(["OVERALL pairwise accuracy", pair_acc])
    print("Saved detail to backtest_euro_results.csv")

if __name__ == "__main__":
    main()
