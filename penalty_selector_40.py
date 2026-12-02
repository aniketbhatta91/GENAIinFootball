"""
PENALTY-TAKER SELECTION on the frozen 40-match study dataset.

Goal (per the study intent): from the players available in a shootout, SELECT the
shortlist most likely to SCORE — not predict every individual kick.

For each match we rank the available takers by estimated scoring probability
(documented career penalty-conversion rate; unknown players fall back to the
dataset base rate) and recommend the top-k. We then measure how well the
selection worked against the players who actually took and scored.

Metrics (the ones that fit a selection task):
  - Recommended-taker conversion : of the players we recommend, % who scored.
                                   The lift over the base rate = value of selecting.
  - Precision@k                  : same thing restricted to the top-k shortlist.
  - Pairwise rank accuracy       : over all (scorer, misser) pairs in a match,
                                   fraction the ranking ordered correctly.
  - Baseline                     : base rate = score if you pick players at random.
"""
import os, json, numpy as np
import penalty_app_server as app

BASE = os.path.dirname(os.path.abspath(__file__))
IDS = json.load(open(os.path.join(BASE, "study_matches_40.json"), encoding="utf-8"))

# reuse the documented rates from the feature model
ns = {"__file__": os.path.join(BASE, "penalty_feature_model_40.py")}
exec(open(os.path.join(BASE, "penalty_feature_model_40.py")).read().split("rows = []")[0], ns)
CAREER_PK = ns["CAREER_PK"]; KEEPER_SAVE = ns["KEEPER_SAVE"]; kicks_for = ns["kicks_for"]

all_kicks = []
for mid in IDS:
    all_kicks += kicks_for(mid)
base_rate = np.mean([k["scored"] for k in all_kicks])

def prob(k):
    pk = CAREER_PK.get(k["taker"], base_rate)
    sv = KEEPER_SAVE.get(k["keeper"], 0.18)
    # scoring prob ~ taker skill tempered by keeper quality (keeper save rate ~0.18 avg)
    return pk * (1 - (sv - 0.18) * 0.8)

matches = {}
for k in all_kicks:
    matches.setdefault(k["mid"], []).append(k)

def pairwise(ranked):
    sc = [k for k in ranked if k["scored"] == 1]
    ms = [k for k in ranked if k["scored"] == 0]
    if not sc or not ms: return None
    good = tot = 0
    for a in sc:
        for b in ms:
            tot += 1
            if prob(a) > prob(b): good += 1
            elif prob(a) == prob(b): good += 0.5
    return good / tot

# ---- evaluate selection at several shortlist sizes ----------------------------
rows_out = []
pair_scores = []
for mid, ks in matches.items():
    ranked = sorted(ks, key=prob, reverse=True)
    pa = pairwise(ranked)
    if pa is not None: pair_scores.append(pa)
    rows_out.append((mid, ranked, pa))

def precision_at_k(k):
    hits = picks = 0
    for mid, ranked, _ in rows_out:
        top = ranked[:k]
        hits += sum(t["scored"] for t in top); picks += len(top)
    return hits / picks if picks else float("nan")

print(f"Frozen 40 | matches {len(matches)} | kicks {len(all_kicks)} | base rate {base_rate:.3f}")
print(f"Pairwise rank accuracy (scorer ranked above misser) = {np.mean(pair_scores):.3f}")
for k in (1, 3, 5):
    print(f"Precision@{k} (top-{k} picks that scored) = {precision_at_k(k):.3f}   "
          f"lift vs base +{precision_at_k(k)-base_rate:+.3f}")

# full recommended set = top-5 per match (a realistic shootout shortlist)
rec_hits = rec_tot = 0
for mid, ranked, _ in rows_out:
    for t in ranked[:5]:
        rec_tot += 1; rec_hits += t["scored"]
print(f"Recommended-taker conversion (top-5/match) = {rec_hits/rec_tot:.3f}")

# ---- save Excel: per-match recommended shortlist + overall summary ------------
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
wb = openpyxl.Workbook(); hf = Font(bold=True, color="FFFFFF"); fl = PatternFill("solid", fgColor="1F4E79")
gp = PatternFill("solid", fgColor="E2EFDA"); rp = PatternFill("solid", fgColor="FCE4D6")

ws = wb.active; ws.title = "Summary"
ws.append(["Metric", "Value", "Interpretation"])
rows_sum = [
    ("Matches", 40, "frozen study set"),
    ("Total penalties", len(all_kicks), ""),
    ("Base rate (random pick)", round(float(base_rate),3), "score if takers chosen at random"),
    ("Pairwise rank accuracy", round(float(np.mean(pair_scores)),3), "scorer ranked above misser"),
    ("Precision@1", round(precision_at_k(1),3), "top pick per match scores this often"),
    ("Precision@3", round(precision_at_k(3),3), "top-3 shortlist conversion"),
    ("Precision@5", round(precision_at_k(5),3), "top-5 shortlist conversion"),
    ("Recommended conversion (top-5)", round(rec_hits/rec_tot,3), f"lift +{rec_hits/rec_tot-base_rate:.3f} over base"),
]
for r in rows_sum: ws.append(list(r))
for c in ws[1]: c.font = hf; c.fill = fl
ws.column_dimensions["A"].width = 30; ws.column_dimensions["B"].width = 12; ws.column_dimensions["C"].width = 42

ws2 = wb.create_sheet("Recommended_Shortlists")
ws2.append(["Match", "Rank", "Recommended taker", "Team", "Est. score prob",
            "Actually took?", "Scored?"])
for c in ws2[1]: c.font = hf; c.fill = fl
for mid, ranked, _ in rows_out:
    for i, t in enumerate(ranked[:5], 1):
        row = [mid, i, t["taker"], t["team"], round(prob(t),3), "yes", "SCORED" if t["scored"] else "missed"]
        ws2.append(row)
        ws2.cell(ws2.max_row, 7).fill = gp if t["scored"] else rp
for col,w in zip("ABCDEFG",[20,6,20,14,14,13,10]): ws2.column_dimensions[col].width = w

wb.save("penalty_selector_40.xlsx"); print("saved penalty_selector_40.xlsx")

# ---- ROC-style chart: ranking quality ----------------------------------------
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
y = np.array([k["scored"] for k in all_kicks]); s = np.array([prob(k) for k in all_kicks])
th = np.r_[s.max()+1e-9, np.sort(np.unique(s))[::-1]]; P=y.sum(); N=len(y)-P; pts=[]
for t in th:
    pr = s>=t; pts.append((((pr)&(y==0)).sum()/N, ((pr)&(y==1)).sum()/P))
pts=sorted(pts); auc=np.trapezoid([b for _,b in pts],[a for a,_ in pts])
plt.figure(figsize=(7.5,6.5))
plt.plot([a for a,_ in pts],[b for _,b in pts],'-o',color="#1f4e79",ms=4,lw=2,
         label=f"Taker-ranking model (AUC {auc:.3f})")
plt.plot([0,1],[0,1],'--',color="#999",label="Random selection (0.50)")
plt.xlabel("False Positive Rate (missers wrongly recommended)")
plt.ylabel("True Positive Rate (scorers correctly recommended)")
plt.title(f"Penalty-taker SELECTION — frozen 40 matches ({len(all_kicks)} kicks)\n"
          f"base rate {base_rate:.0%}, pairwise rank acc {np.mean(pair_scores):.0%}")
plt.legend(loc="lower right"); plt.grid(alpha=.3); plt.tight_layout()
plt.savefig("penalty_selector_40_roc.png",dpi=150); print("saved penalty_selector_40_roc.png")
