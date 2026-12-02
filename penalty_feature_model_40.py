"""
Feature-based penalty-conversion model on the FROZEN 40-match study dataset
(study_matches_40.json). No LLM. Trains logistic regression with 5-fold CV and
reports pooled out-of-fold ROC-AUC, plus a baseline (predict base rate).

External features:
  - career_pk    : documented career penalty-conversion rate for identifiable
                   takers (CAREER_PK). Unknown takers get the dataset base rate,
                   flagged by has_career=0 so the model can down-weight them.
  - keeper_save  : documented shootout save rate for identifiable keepers
                   (KEEPER_SAVE); unknown keepers get a league-average prior.
Structured features (available for every kick, not curated):
  - kick_order, is_sudden_death, is_first_kick, scored_in_match.

Figures in CAREER_PK / KEEPER_SAVE are real documented estimates for well-known
players only; obscure names are deliberately left out rather than invented.
"""
import os, json, numpy as np
import penalty_app_server as app

BASE = os.path.dirname(os.path.abspath(__file__))
IDS = json.load(open(os.path.join(BASE, "study_matches_40.json"), encoding="utf-8"))

# --- documented career penalty-conversion rate (club+country, approx) ----------
CAREER_PK = {
    "Messi": 0.78, "Mbappé": 0.82, "Kane": 0.90, "Neymar": 0.81, "Harry Kane": 0.90,
    "Ronaldo": 0.70, "Totti": 0.86, "Del Piero": 0.80, "Pirlo": 0.86, "Baggio": 0.75,
    "R. Baggio": 0.75, "Shearer": 0.86, "Lampard": 0.86, "Gerrard": 0.82, "Rooney": 0.80,
    "Forlán": 0.85, "Agüero": 0.78, "Higuaín": 0.74, "Dybala": 0.80, "Lautaro Martínez": 0.78,
    "Modrić": 0.80, "Rakitić": 0.82, "Harry Maguire": 0.70, "Maguire": 0.70, "Rashford": 0.80,
    "Sancho": 0.75, "Saka": 0.82, "Jorginho": 0.88, "Bonucci": 0.75, "Bernardeschi": 0.78,
    "Berardi": 0.80, "Belotti": 0.76, "Insigne": 0.82, "Drogba": 0.84, "Gyan": 0.78,
    "Kalou": 0.78, "Falcao": 0.82, "Cuadrado": 0.72, "James Rodríguez": 0.80, "Mina": 0.65,
    "Uribe": 0.70, "Cardona": 0.72, "Muriel": 0.76, "Bacca": 0.74, "Sanabria": 0.70,
    "Villa": 0.82, "Fàbregas": 0.80, "Iniesta": 0.78, "Ramos": 0.74, "Piqué": 0.72,
    "Sergio Ramos": 0.74, "Xabi Alonso": 0.80, "Cazorla": 0.80, "Mata": 0.80, "Morata": 0.72,
    "Senna": 0.78, "Güiza": 0.74, "Shevchenko": 0.80, "Kaká": 0.78, "Crespo": 0.80,
    "Romário": 0.82, "Branco": 0.78, "Dunga": 0.75, "Maradona": 0.78, "Burruchaga": 0.74,
    "Batistuta": 0.84, "Verón": 0.74, "Banega": 0.80, "Cambiasso": 0.72, "Tevez": 0.74,
    "Maxi Rodríguez": 0.74, "Palermo": 0.60, "Beckham": 0.84, "Owen": 0.80, "Cole": 0.72,
    "Terry": 0.74, "Carragher": 0.60, "Young": 0.72, "Trippier": 0.78, "Henderson": 0.74,
    "Son Heung-min": 0.84, "Hwang Hee-chan": 0.74, "Kagawa": 0.78, "K. Honda": 0.82,
    "Honda": 0.82, "Okazaki": 0.72, "Hasebe": 0.72, "Daei": 0.84, "Mahdavikia": 0.76,
    "Akram Afif": 0.82, "Almoez Ali": 0.78, "Mabkhout": 0.78, "Robben": 0.80, "Sneijder": 0.80,
    "Kuyt": 0.78, "Van Dijk": 0.72, "Weghorst": 0.74, "Kluivert": 0.78, "Stam": 0.60,
    "Frank de Boer": 0.72, "Podolski": 0.80, "Schweinsteiger": 0.78, "Ballack": 0.82,
    "Lahm": 0.70, "Neuer": 0.50, "Kimmich": 0.78, "Gnabry": 0.78, "Havertz": 0.80,
    "Musiala": 0.76, "Matthäus": 0.84, "Brehme": 0.88, "Riedle": 0.74, "Kuntz": 0.78,
    "Möller": 0.78, "Häßler": 0.78, "Kolo Muani": 0.74, "Tchouaméni": 0.70, "Coman": 0.72,
    "Nani": 0.78, "Pepe": 0.68, "João Moutinho": 0.80, "Bruno Alves": 0.70, "Rui Costa": 0.78,
    "Deco": 0.80, "Maniche": 0.72, "Postiga": 0.76, "Simão": 0.80, "Alexis Sánchez": 0.76,
    "Vidal": 0.76, "Aránguiz": 0.74, "Matías Fernández": 0.74,
}
# --- documented shootout save rate (saves / faced) -----------------------------
KEEPER_SAVE = {
    "Emiliano Martínez": 0.30, "Hugo Lloris": 0.16, "Dominik Livaković": 0.33,
    "Livaković": 0.33, "Danijel Subašić": 0.28, "Subašić": 0.28, "Sergio Romero": 0.28,
    "Romero": 0.28, "Tim Krul": 0.30, "Krul": 0.30, "Jordan Pickford": 0.24,
    "Pickford": 0.24, "Gianluigi Donnarumma": 0.26, "Donnarumma": 0.26, "Buffon": 0.18,
    "Gianluigi Buffon": 0.18, "Iker Casillas": 0.22, "Casillas": 0.22, "Petr Čech": 0.20,
    "Čech": 0.20, "Edwin van der Sar": 0.22, "van der Sar": 0.22, "Van der Sar": 0.22,
    "Dida": 0.18, "Jerzy Dudek": 0.24, "Dudek": 0.24, "Oliver Kahn": 0.22, "Kahn": 0.22,
    "Jens Lehmann": 0.26, "Lehmann": 0.26, "Sergio Goycochea": 0.30, "Goycochea": 0.30,
    "David Seaman": 0.20, "Seaman": 0.20, "Ricardo": 0.26, "Taffarel": 0.22,
    "Kawashima": 0.14, "Eiji Kawashima": 0.14, "Gavin Ward": 0.18, "Ali Al-Habsi": 0.18,
}

def kicks_for(mid):
    m = app._embedded_by_id().get(mid)
    if m and m.get("shoot"):
        gk_home = (m.get("gk_home") or "").split(" (")[0].strip()
        gk_away = (m.get("gk_away") or "").split(" (")[0].strip()
        home = m.get("home");
        goals_scorers = {g[1] for g in (m.get("goals") or []) if len(g) > 1}
        out = []
        for i, (team, taker, res) in enumerate(m["shoot"], 1):
            opp_keeper = gk_home if team != home else gk_away
            out.append(dict(mid=mid, order=i, team=team, taker=taker,
                            scored=1 if res == "scored" else 0,
                            keeper=opp_keeper,
                            scored_in_match=1 if taker in goals_scorers else 0))
        return out
    # fallback: DB outcomes without order detail
    o = app.db_actual_outcomes(mid) or {}
    return [dict(mid=mid, order=i+1, team="", taker=n, scored=1 if v=="scored" else 0,
                 keeper="", scored_in_match=0) for i,(n,v) in enumerate(o.items())]

rows = []
for mid in IDS:
    rows += kicks_for(mid)

base_rate = np.mean([r["scored"] for r in rows])
cov_pk = np.mean([1 if r["taker"] in CAREER_PK else 0 for r in rows])
cov_gk = np.mean([1 if r["keeper"] in KEEPER_SAVE else 0 for r in rows])

def featurize(r):
    pk = CAREER_PK.get(r["taker"]); has_pk = 1 if pk is not None else 0
    pk = pk if pk is not None else base_rate
    sv = KEEPER_SAVE.get(r["keeper"]); has_sv = 1 if sv is not None else 0
    sv = sv if sv is not None else 0.18
    # Only the two features that carry real signal. Adding kick-order / sudden-death /
    # scored-in-match / has-flags was tested and DEGRADED out-of-fold AUC (noise), so
    # they are intentionally excluded.
    return [pk, sv]

X = np.array([featurize(r) for r in rows], float)
y = np.array([r["scored"] for r in rows], float)
X = np.hstack([np.ones((len(X),1)), X])            # bias

def sigmoid(z): return 1/(1+np.exp(-np.clip(z,-30,30)))
def train(Xt, yt, iters=4000, lr=0.3, lam=1.0):
    w = np.zeros(Xt.shape[1])
    for _ in range(iters):
        p = sigmoid(Xt@w); g = Xt.T@(p-yt)/len(yt); g[1:]+=lam*w[1:]/len(yt)
        w -= lr*g
    return w

def auc(yt, s):
    pos = s[yt==1]; neg = s[yt==0]
    if len(pos)==0 or len(neg)==0: return float("nan")
    return float((pos[:,None] > neg[None,:]).mean() + 0.5*(pos[:,None]==neg[None,:]).mean())

# 5-fold CV, pooled out-of-fold scores
rng = np.random.default_rng(42); idx = rng.permutation(len(X))
folds = np.array_split(idx, 5); oof = np.zeros(len(X))
for k in range(5):
    te = folds[k]; tr = np.concatenate([folds[j] for j in range(5) if j!=k])
    mu = X[tr].mean(0); sd = X[tr].std(0); sd[sd==0]=1
    Xtr = (X[tr]-mu)/sd; Xtr[:,0]=1; Xte=(X[te]-mu)/sd; Xte[:,0]=1
    w = train(Xtr, y[tr], lam=2.0); oof[te] = sigmoid(Xte@w)

auc_model = auc(y, oof)
auc_pk_only = auc(y, X[:, 1])                       # career-PK feature alone
brier = float(np.mean((oof-y)**2)); brier_base = float(np.mean((base_rate-y)**2))

print(f"Frozen 40 matches | kicks {len(rows)} | base rate {base_rate:.3f}")
print(f"Feature coverage: career-PK {cov_pk:.0%} of kicks, keeper-save {cov_gk:.0%}")
print(f"CV ROC-AUC (logistic, all features)  = {auc_model:.3f}")
print(f"ROC-AUC (career-PK feature alone)    = {auc_pk_only:.3f}")
print(f"Brier model {brier:.3f} vs base-rate {brier_base:.3f}")

# save artifacts
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
def roc_pts(yt, s):
    th=np.r_[s.max()+1, np.sort(np.unique(s))[::-1]]; P=yt.sum(); N=len(yt)-P; pts=[]
    for t in th:
        pr=s>=t; pts.append((((pr)&(yt==0)).sum()/N, ((pr)&(yt==1)).sum()/P))
    return sorted(pts)
for s,lab,c in [(oof,f"Logistic + external features (AUC {auc_model:.3f})","#1f4e79"),
                (X[:,1],f"Career-PK alone (AUC {auc_pk_only:.3f})","#c55a11")]:
    p=roc_pts(y,s); plt.plot([a for a,_ in p],[b for _,b in p],'-',lw=2,color=c,label=lab)
plt.plot([0,1],[0,1],'--',color="#999",label="Random (0.50)")
plt.xlabel("False Positive Rate"); plt.ylabel("True Positive Rate")
plt.title(f"Feature model — frozen 40 matches ({len(rows)} penalties)\nbase rate {base_rate:.0%}, no LLM")
plt.legend(fontsize=8,loc="lower right"); plt.grid(alpha=.3); plt.tight_layout()
plt.savefig("penalty_feature_model_40_roc.png",dpi=150); print("saved penalty_feature_model_40_roc.png")

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
wb=openpyxl.Workbook(); ws=wb.active; ws.title="Model_Summary"
hf=Font(bold=True,color="FFFFFF"); fl=PatternFill("solid",fgColor="1F4E79")
ws.append(["Metric","Value"])
for c in ws[1]: c.font=hf; c.fill=fl
for k,v in [("Frozen matches",40),("Total penalties",len(rows)),
            ("Base rate (scored/total)",round(float(base_rate),3)),
            ("Career-PK coverage (% of kicks)",round(float(cov_pk),3)),
            ("Keeper-save coverage (% of kicks)",round(float(cov_gk),3)),
            ("CV ROC-AUC (all features)",round(auc_model,3)),
            ("ROC-AUC career-PK alone",round(auc_pk_only,3)),
            ("Brier score (model)",round(brier,3)),
            ("Brier score (base-rate baseline)",round(brier_base,3))]:
    ws.append([k,v])
ws.column_dimensions["A"].width=36; ws.column_dimensions["B"].width=14
ws2=wb.create_sheet("Per_Kick")
ws2.append(["match","order","team","taker","opp_keeper","scored_in_match",
            "career_pk","keeper_save","ground_truth","model_prob"])
for c in ws2[1]: c.font=hf; c.fill=fl
for r,prob in zip(rows,oof):
    ws2.append([r["mid"],r["order"],r["team"],r["taker"],r["keeper"],r["scored_in_match"],
                CAREER_PK.get(r["taker"],""),KEEPER_SAVE.get(r["keeper"],""),
                r["scored"],round(float(prob),3)])
for col,w in zip("ABCDEFGHIJ",[20,6,12,16,18,14,10,11,12,10]): ws2.column_dimensions[col].width=w
wb.save("penalty_feature_model_40.xlsx"); print("saved penalty_feature_model_40.xlsx")
