"""
Backtest the LLM penalty model on Asian football matches.

Runs on YOUR machine (needs ANTHROPIC_API_KEY / GROQ_API_KEY set in this terminal),
because the LLM call uses your key. For each Asian match it feeds the 0-120 minute
commentary to the LLM model, then compares the prediction against the held-back
shootout outcome, and reports aggregate accuracy across all matches.

Run:
    python backtest_llm.py
"""
import sys, csv, time
import penalty_app_server as app
import llm_insights

MODEL = "llm"                     # change to "offline" or "roberta" to compare
LIMIT = 50                        # cap on number of matches

def is_asian(comp):
    comp = (comp or "")
    return ("AFC" in comp) or ("Asian" in comp)

def collect_asian():
    seen, out = set(), []
    for m in app.db_list_matches():                 # DB + embedded, deduped
        if m["match_id"] in seen:
            continue
        if is_asian(m.get("competition")):
            seen.add(m["match_id"]); out.append(m)
    return out

def main():
    prov = llm_insights._provider()[0]
    print("=" * 68)
    print("LLM Asian-football penalty backtest")
    print("Provider:", prov or "NONE (set ANTHROPIC_API_KEY or GROQ_API_KEY!)",
          "| model set:", MODEL)
    if MODEL == "llm" and not prov:
        print("\nNo LLM key found in this terminal — the model would fall back to offline.")
        print("Set your key first, e.g.  set ANTHROPIC_API_KEY=sk-ant-...  then rerun.")
        return
    matches = collect_asian()[:LIMIT]
    print("Asian matches found:", len(matches),
          "(target 50 — add AFC Champions League / AFC Cup / WC qualifiers for more)")
    print("=" * 68)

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
        rows.append([mid, m["home_team"], m["away_team"],
                     ev.get("reco_rate"), ev.get("accuracy"), ev.get("n_with_outcome")])
        print(f"[{i}/{len(matches)}] {m['home_team']} v {m['away_team']:<16} "
              f"reco-conv={ev.get('reco_rate')}%  pairwise={ev.get('accuracy')}%")
        time.sleep(0.3)   # be gentle on the API

    print("=" * 68)
    reco_acc = round(100 * tot_reco_scored / tot_reco) if tot_reco else None
    pair_acc = round(100 * tot_correct / tot_pairs) if tot_pairs else None
    print(f"MATCHES SCORED           : {len(rows)}")
    print(f"RECOMMENDED-TAKER ACCURACY: {reco_acc}%  ({tot_reco_scored}/{tot_reco} recommended takers actually scored)")
    print(f"PAIRWISE RANK ACCURACY    : {pair_acc}%  (noisy: who misses on the day is largely chance)")
    print("=" * 68)

    with open("backtest_llm_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["match_id", "home", "away", "reco_conversion_%", "pairwise_%", "n_with_outcome"])
        w.writerows(rows)
        w.writerow([])
        w.writerow(["OVERALL reco-taker accuracy", reco_acc])
        w.writerow(["OVERALL pairwise accuracy", pair_acc])
    print("Saved detail to backtest_llm_results.csv")

if __name__ == "__main__":
    main()
