"""
Full evaluation (leader's steps 2-6) powered by ONE LLM — defaults to Claude Fable.
Output matches the asian_cup_summary_evaluation format:
  - Summary            : per approach -> Total obs, Scored(1), Missed(0), TP, FP, FN, TN,
                         Precision, Recall, F1, Accuracy
  - Tournament_Split   : same, per tournament
  - Detailed_Observations : one row per taker, ground_truth + each approach's 1/0 prediction

Positive prediction = RECOMMENDED. Positive outcome = actually scored.
  TP=rec&scored  FP=rec&missed  FN=not-rec&scored  TN=not-rec&missed
  Precision=TP/(TP+FP)  Recall=TP/(TP+FN)  Accuracy=(TP+TN)/all  F1=2PR/(P+R)

RUN (Fable is an Anthropic model):
    pip install openpyxl
    $env:ANTHROPIC_API_KEY="sk-ant-..."
    $env:ANTHROPIC_MODEL="claude-fable-5"
    python backtest_fable.py

To restrict to Asian Cup only (to match the sample), set ONLY_ASIAN = True.
"""
import os, re, json, time, sqlite3
import penalty_app_server as app
import llm_insights

THRESH = 60
LIMIT = 40
DELAY = 1.0
ONLY_ASIAN = False          # True -> only AFC Asian Cup matches (like the sample file)
OUT = "fable_summary_evaluation.xlsx"

# ------------------------------------------------------------- LLM helpers
def _client():
    name, key, base, model = llm_insights._provider()
    if not name:
        raise SystemExit("No LLM key set. Set ANTHROPIC_API_KEY (+ ANTHROPIC_MODEL=claude-fable-5).")
    from openai import OpenAI
    return OpenAI(api_key=key, base_url=base), model, name

def _chat(client, model, prompt, system="Reply ONLY with JSON.", max_tokens=1600):
    def call(effort):
        kw = dict(model=model, temperature=0, max_tokens=max_tokens,
                  messages=[{"role": "system", "content": system},
                            {"role": "user", "content": prompt}])
        if effort:
            kw["extra_body"] = {"reasoning_effort": effort}
        return client.chat.completions.create(**kw)
    last = None
    for attempt in range(6):
        try:
            try:
                r = call("low")
            except Exception:
                r = call(None)
            m = r.choices[0].message
            return (m.content or "").strip() or (getattr(m, "reasoning", "") or "").strip()
        except Exception as e:
            last = e; msg = str(e).lower()
            if "quota" in msg or "insufficient" in msg or "billing" in msg:
                raise SystemExit("Key has no credits/quota — add billing or use another provider key.")
            if "rate" in msg or "429" in msg or "overload" in msg or "timeout" in msg:
                wait = min(60, 5 * (2 ** attempt))
                print(f"     rate-limited, waiting {wait}s..."); time.sleep(wait); continue
            raise
    raise last

def _loads(txt):
    core = txt[txt.find("{"): txt.rfind("}") + 1]
    try: return json.loads(core)
    except Exception: return {}

def _get(d, name):
    if name in d: return d[name]
    low = {str(k).lower(): v for k, v in d.items()}
    if name.lower() in low: return low[name.lower()]
    sur = name.split()[-1].lower()
    for k, v in d.items():
        if str(k).split()[-1].lower() == sur: return v
    return None

# ------------------------------------------------------------- data helpers
def tournament(comp):
    return re.sub(r"\s*\d{4}.*$", "", comp or "").strip() or "Other"

def last20(commentary):
    out = []
    for ln in commentary.split("\n"):
        m = re.match(r"\[(\d+)", ln)
        if (m and 100 <= int(m.group(1)) <= 120) or ln.startswith("[AET]"):
            out.append(ln)
    head = "\n".join(commentary.split("\n")[:8])
    return head + "\n...\n" + "\n".join(out) + "\n"

def taker_teams(mid):
    emb = app._embedded_by_id().get(mid)
    if emb:
        return {tk: team for team, tk, _ in emb["shoot"]
                if "taker" not in tk.lower() and "kick" not in tk.lower()}
    try:
        con = sqlite3.connect(app.db_path())
        rows = con.execute("SELECT taker, team FROM shootout_kicks WHERE match_id=?", (mid,)).fetchall()
        con.close()
        return {tk: tm for tk, tm in rows if tk and "taker" not in tk.lower() and "kick" not in tk.lower()}
    except Exception:
        return {}

def collect():
    seen, out = set(), []
    for m in app.db_list_matches():
        if m["match_id"] in seen: continue
        if ONLY_ASIAN and "Asian Cup" not in (m.get("competition") or ""): continue
        seen.add(m["match_id"]); out.append(m)
    # Frozen 40-match study dataset: if study_matches_40.json is present, use EXACTLY
    # those matches, in that fixed order, so every re-run is reproducible.
    frozen_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "study_matches_40.json")
    if os.path.exists(frozen_path):
        import json as _json
        frozen = _json.load(open(frozen_path, encoding="utf-8"))
        by_id = {m["match_id"]: m for m in out}
        picked = [by_id[mid] for mid in frozen if mid in by_id]
        missing = [mid for mid in frozen if mid not in by_id]
        if missing:
            print("WARNING: frozen matches not found and skipped:", missing)
        print(f"Using frozen study dataset: {len(picked)} matches from study_matches_40.json")
        return picked
    return out

# ------------------------------------------------------------- approaches -> {name: rec(bool)}
def ap_recommend_all(client, model, commentary, names):
    return {n: True for n in names}

def ap_sentiment(client, model, commentary, names):
    p = ("Rate each listed footballer's PENALTY-TAKING suitability 0-100 using your knowledge of "
         "their real penalty record plus the commentary. JSON name->integer.\n\nPlayers: "
         + ", ".join(names) + "\n\nCommentary:\n" + commentary[:3000])
    d = _loads(_chat(client, model, p)); out = {}
    for n in names:
        try: out[n] = float(_get(d, n)) >= THRESH
        except Exception: out[n] = False
    return out

def ap_recommend(client, model, commentary, names):
    p = ('For each listed footballer, would you RECOMMEND them to take a penalty in a shootout, '
         'based on this match and your knowledge? JSON name->{"recommend": true/false}.\n\nPlayers: '
         + ", ".join(names) + "\n\nCommentary:\n" + commentary[:3000])
    d = _loads(_chat(client, model, p)); out = {}
    for n in names:
        v = _get(d, n); out[n] = bool(v.get("recommend")) if isinstance(v, dict) else bool(v)
    return out

def _summaries(client, model, commentary, names):
    p = ("Summarise each listed player's performance in this match in one short sentence. "
         "JSON name->string.\n\nPlayers: " + ", ".join(names) + "\n\nCommentary:\n" + commentary[:3500])
    d = _loads(_chat(client, model, p, max_tokens=1800))
    return {n: str(_get(d, n) or "") for n in names}

def ap_twoagent_sentiment(client, model, commentary, names):
    summ = _summaries(client, model, commentary, names)
    block = "\n".join(f"- {n}: {summ[n]}" for n in names)
    p = ("Based on these performance summaries plus your knowledge, rate each player's penalty "
         "suitability 0-100. JSON name->integer.\n\n" + block)
    d = _loads(_chat(client, model, p)); out = {}
    for n in names:
        try: out[n] = float(_get(d, n)) >= THRESH
        except Exception: out[n] = False
    return out

def ap_twoagent_recommend(client, model, commentary, names):
    summ = _summaries(client, model, commentary, names)
    block = "\n".join(f"- {n}: {summ[n]}" for n in names)
    p = ('Based on these summaries, should each player be allowed to take a penalty? Give a '
         'confidence and reason. JSON name->{"recommend": true/false, "confidence":0-100, "reason":"..."}.\n\n'
         + block)
    d = _loads(_chat(client, model, p)); out = {}
    for n in names:
        v = _get(d, n); out[n] = bool(v.get("recommend")) if isinstance(v, dict) else bool(v)
    return out

# (label, function, scope)
APPROACHES = [
    ("Baseline: Recommend All",               ap_recommend_all,      "full"),
    ("Full Match Sentiment",                  ap_sentiment,          "full"),
    ("Last 20 Mins Sentiment (Step 2)",       ap_sentiment,          "last20"),
    ("Full Match Recommendation (Step 5)",    ap_recommend,          "full"),
    ("Last 20 Mins Recommendation (Step 5)",  ap_recommend,          "last20"),
    ("Two-Agent Full Sentiment (Step 6)",     ap_twoagent_sentiment, "full"),
    ("Two-Agent Last 20 Sentiment (Step 6)",  ap_twoagent_sentiment, "last20"),
    ("Two-Agent Full Recommend (Step 6)",     ap_twoagent_recommend, "full"),
    ("Two-Agent Last 20 Recommend (Step 6)",  ap_twoagent_recommend, "last20"),
]

def metrics(tp, fp, fn, tn):
    tot = tp + fp + fn + tn
    P = tp / (tp + fp) if (tp + fp) else None
    R = tp / (tp + fn) if (tp + fn) else None
    F = (2 * P * R / (P + R)) if (P and R and (P + R) > 0) else (0.0 if P is not None and R is not None else None)
    A = (tp + tn) / tot if tot else None
    r1 = lambda x: round(100 * x, 1) if x is not None else None
    return r1(P), r1(R), r1(F), r1(A)

CACHE = "fable_cache.json"

def load_cache():
    if os.path.exists(CACHE):
        try:
            c = json.load(open(CACHE, encoding="utf-8"))
            print(f"Resuming from {CACHE}: {sum(len(v) for v in c.get('preds',{}).values())} cached predictions")
            return c
        except Exception:
            pass
    return {"obs": [], "gt": {}, "preds": {}}

def save_cache(cache):
    tmp = CACHE + ".tmp"
    json.dump(cache, open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, CACHE)

def main():
    client, model, prov = _client()
    short = "Fable" if "fable" in model.lower() else model
    print(f"Model: {model}  (provider {prov})  label='{short}'")
    matches = collect()[:LIMIT]
    print("Matches:", len(matches), "| ONLY_ASIAN:", ONLY_ASIAN)

    cache = load_cache()
    obs = cache["obs"]                           # list of dicts
    gt = {tuple(k.split("\t")): v for k, v in cache["gt"].items()}
    preds = {lab: {tuple(k.split("\t")): v for k, v in d.items()}
             for lab, d in cache["preds"].items()}
    have_obs = {(o["match"], o["player"]) for o in obs}

    def flush():
        cache["obs"] = obs
        cache["gt"] = {f"{a}\t{b}": v for (a, b), v in gt.items()}
        cache["preds"] = {lab: {f"{a}\t{b}": v for (a, b), v in d.items()}
                          for lab, d in preds.items()}
        save_cache(cache)

    try:
        for label, func, scope in APPROACHES:
            print("\n=== approach:", label, "===")
            preds.setdefault(label, {})
            for i, mobj in enumerate(matches, 1):
                mid = mobj["match_id"]; tn = tournament(mobj.get("competition"))
                outcomes = app.db_actual_outcomes(mid)
                full = app.db_commentary_0_120(mid)
                if not full or not outcomes: continue
                names = list(outcomes.keys())
                # resume: skip if every taker for this match+approach is already done
                if all((mid, n) in preds[label] for n in names):
                    continue
                commentary = full if scope == "full" else last20(full)
                teams = taker_teams(mid)
                try:
                    rec = func(client, model, commentary, names)
                except SystemExit:
                    raise
                except Exception as e:
                    print(f"  [{i}] {mid} ERROR {type(e).__name__}"); time.sleep(DELAY); continue
                for n in names:
                    g = 1 if outcomes[n] == "scored" else 0
                    preds[label][(mid, n)] = 1 if rec.get(n) else 0
                    if (mid, n) not in have_obs:
                        gt[(mid, n)] = g; have_obs.add((mid, n))
                        obs.append({"match": mid, "tournament": tn, "player": n,
                                    "team": teams.get(n, ""), "gt": g})
                print(f"  [{i}/{len(matches)}] {mid}")
                flush()                          # checkpoint after every match
                if func is not ap_recommend_all:
                    time.sleep(DELAY)
    except SystemExit as e:
        print("\nStopped early:", e)
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    finally:
        flush()
        allowed = {mobj["match_id"] for mobj in matches}
        build_excel(obs, gt, preds, short, allowed)   # report ONLY the frozen study matches

    # done
    return

def build_excel(obs, gt, preds, short, allowed=None):
    if allowed is not None:
        obs = [o for o in obs if o["match"] in allowed]
    def counts(label, filt=None):
        tp = fp = fn = tn = 0; s = m = 0
        for o in obs:
            key = (o["match"], o["player"])
            if filt and not filt(o): continue
            g = gt[key]; p = preds.get(label, {}).get(key, 0)
            if g == 1: s += 1
            else: m += 1
            if p == 1 and g == 1: tp += 1
            elif p == 1 and g == 0: fp += 1
            elif p == 0 and g == 1: fn += 1
            else: tn += 1
        return s, m, tp, fp, fn, tn

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    wb = Workbook(); NAVY = "1F3A5F"
    sd = Side(style="thin", color="BFBFBF"); bd = Border(sd, sd, sd, sd)
    def hdr(ws, n):
        for j in range(1, n + 1):
            c = ws.cell(1, j); c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=NAVY); c.border = bd
            c.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = 13

    # Summary
    ws = wb.active; ws.title = "Summary"
    ws.append(["Model Name", "Total Observations", "Scored (1) [GT]", "Missed (0) [GT]",
               "TP", "FP", "FN", "TN", "Precision (%)", "Recall (%)", "F1 Score (%)", "Accuracy (%)"])
    for label, _, _ in APPROACHES:
        s, m, tp, fp, fn, tn = counts(label)
        P, R, F, A = metrics(tp, fp, fn, tn)
        ws.append([f"{short}: {label}", s + m, s, m, tp, fp, fn, tn, P, R, F, A])
    hdr(ws, 12); ws.column_dimensions["A"].width = 40

    # Tournament_Split
    ws2 = wb.create_sheet("Tournament_Split")
    ws2.append(["Tournament", "Model Name", "Total Observations", "Scored (1) [GT]", "Missed (0) [GT]",
                "TP", "FP", "FN", "TN", "Precision (%)", "Recall (%)", "F1 Score (%)", "Accuracy (%)"])
    tours = sorted({o["tournament"] for o in obs})
    for t in tours:
        for label, _, _ in APPROACHES:
            s, m, tp, fp, fn, tn = counts(label, filt=lambda o, t=t: o["tournament"] == t)
            P, R, F, A = metrics(tp, fp, fn, tn)
            ws2.append([t, f"{short}: {label}", s + m, s, m, tp, fp, fn, tn, P, R, F, A])
    hdr(ws2, 13); ws2.column_dimensions["A"].width = 26; ws2.column_dimensions["B"].width = 40

    # Detailed_Observations
    ws3 = wb.create_sheet("Detailed_Observations")
    pred_cols = [f"pred_{re.sub(r'[^a-z0-9]+','_',l.lower()).strip('_')}" for l, _, _ in APPROACHES]
    ws3.append(["match", "tournament", "player", "team", "ground_truth"] + pred_cols)
    for o in obs:
        key = (o["match"], o["player"])
        row = [o["match"], o["tournament"], o["player"], o["team"], o["gt"]]
        row += [preds.get(l, {}).get(key, 0) for l, _, _ in APPROACHES]
        ws3.append(row)
    hdr(ws3, 5 + len(APPROACHES))
    for col in "ABC": ws3.column_dimensions[col].width = 20

    try:
        wb.save(OUT)
    except PermissionError:
        import time as _t
        alt = OUT.replace(".xlsx", f"_{int(_t.time())}.xlsx")
        wb.save(alt)
        print(f"NOTE: '{OUT}' was open/locked (close it in Excel). Saved to '{alt}' instead.")
        return
    print("\nSaved", OUT)
    print("\nSUMMARY (F1):")
    for label, _, _ in APPROACHES:
        s, m, tp, fp, fn, tn = counts(label); P, R, F, A = metrics(tp, fp, fn, tn)
        print(f"  {label:40s} P={P} R={R} F1={F} Acc={A}  (obs={s+m}, 1={s}, 0={m})")

if __name__ == "__main__":
    main()
