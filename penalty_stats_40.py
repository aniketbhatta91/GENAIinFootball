"""
Statistical finalization for the penalty-taker SELECTION study (frozen 40).
Adds what a reviewer needs: 95% bootstrap confidence intervals and a
significance test of the selector's lift over the base rate.

Bootstrap resamples MATCHES (cluster bootstrap), not individual kicks, because
kicks within a match are not independent.
"""
import os, json, numpy as np
import penalty_app_server as app

BASE = os.path.dirname(os.path.abspath(__file__))
IDS = json.load(open(os.path.join(BASE, "study_matches_40.json"), encoding="utf-8"))
ns = {"__file__": os.path.join(BASE, "penalty_feature_model_40.py")}
exec(open(os.path.join(BASE, "penalty_feature_model_40.py")).read().split("rows = []")[0], ns)
CAREER_PK = ns["CAREER_PK"]; KEEPER_SAVE = ns["KEEPER_SAVE"]; kicks_for = ns["kicks_for"]

matches = [kicks_for(mid) for mid in IDS]
all_kicks = [k for ks in matches for k in ks]
base_rate = np.mean([k["scored"] for k in all_kicks])

def prob(k):
    pk = CAREER_PK.get(k["taker"], base_rate); sv = KEEPER_SAVE.get(k["keeper"], 0.18)
    return pk * (1 - (sv - 0.18) * 0.8)

def precision_at_k(ms, k):
    hits = picks = 0
    for ks in ms:
        top = sorted(ks, key=prob, reverse=True)[:k]
        hits += sum(t["scored"] for t in top); picks += len(top)
    return hits / picks if picks else float("nan")

def pairwise(ms):
    good = tot = 0
    for ks in ms:
        sc = [k for k in ks if k["scored"]==1]; mis=[k for k in ks if k["scored"]==0]
        for a in sc:
            for b in mis:
                tot += 1
                good += 1 if prob(a)>prob(b) else 0.5 if prob(a)==prob(b) else 0
    return good/tot if tot else float("nan")

def auc(ms):
    y=np.array([k["scored"] for ks in ms for k in ks]); s=np.array([prob(k) for ks in ms for k in ks])
    pos=s[y==1]; neg=s[y==0]
    return float((pos[:,None]>neg[None,:]).mean()+0.5*(pos[:,None]==neg[None,:]).mean())

def base(ms):
    y=[k["scored"] for ks in ms for k in ks]; return np.mean(y)

stats = {"base_rate":base, "precision@1":lambda m:precision_at_k(m,1),
         "precision@3":lambda m:precision_at_k(m,3), "precision@5":lambda m:precision_at_k(m,5),
         "pairwise_rank_acc":pairwise, "auc":auc}
point = {k:f(matches) for k,f in stats.items()}

# cluster bootstrap over matches
rng = np.random.default_rng(7); B=5000; boot={k:[] for k in stats}
for _ in range(B):
    samp=[matches[i] for i in rng.integers(0,len(matches),len(matches))]
    for k,f in stats.items():
        try: boot[k].append(f(samp))
        except Exception: pass
ci={k:(np.percentile(v,2.5),np.percentile(v,97.5)) for k,v in boot.items()}

# significance: is precision@1 lift over base rate > 0? bootstrap the difference
diff=np.array(boot["precision@1"])-np.array(boot["base_rate"])
p_boot=float(np.mean(diff<=0))  # one-sided bootstrap p-value

print(f"Frozen 40 | matches {len(matches)} | kicks {len(all_kicks)} | base rate {base_rate:.3f}\n")
print(f"{'metric':22}{'point':>8}   95% CI")
for k in stats:
    lo,hi=ci[k]; print(f"{k:22}{point[k]:>8.3f}   [{lo:.3f}, {hi:.3f}]")
print(f"\nPrecision@1 lift over base rate = {point['precision@1']-point['base_rate']:+.3f}")
print(f"One-sided bootstrap p-value (lift>0) = {p_boot:.4f}  "
      f"({'significant' if p_boot<0.05 else 'NOT significant'} at 0.05)")

# save
import openpyxl
from openpyxl.styles import Font, PatternFill
wb=openpyxl.Workbook(); ws=wb.active; ws.title="Stats_Final"
hf=Font(bold=True,color="FFFFFF"); fl=PatternFill("solid",fgColor="1F4E79")
ws.append(["Metric","Point estimate","95% CI low","95% CI high"])
for c in ws[1]: c.font=hf; c.fill=fl
for k in stats:
    lo,hi=ci[k]; ws.append([k,round(point[k],3),round(lo,3),round(hi,3)])
ws.append([])
ws.append(["Precision@1 lift over base",round(point['precision@1']-point['base_rate'],3)])
ws.append(["One-sided bootstrap p-value",round(p_boot,4)])
ws.append(["Significant at 0.05?", "YES" if p_boot<0.05 else "NO"])
ws.append(["Bootstrap resamples",B]); ws.append(["Bootstrap unit","match (cluster)"])
ws.column_dimensions["A"].width=30
for col in "BCD": ws.column_dimensions[col].width=14
wb.save("penalty_stats_40.xlsx"); print("\nsaved penalty_stats_40.xlsx")
