"""
Advanced penalty-prediction backtest (leader's request, steps 1-6).

ONE shortlisted LLM, multiple approaches, on FULL match and LAST-20-minutes commentary:
  sentiment          : rate 0-100 suitability          (score >= THRESH -> recommended)
  recommend          : "recommend to take a penalty?"  (yes -> recommended) + confidence
  twoagent_sentiment : agent1 summarises each player -> agent2 rates 0-100
  twoagent_recommend : agent1 summarises each player -> agent2 says allow? + confidence+reason

For every approach it records Precision / Recall / F1 and the number of observations
(shots that actually scored = 1, failed = 0), overall AND split by tournament.

Positive prediction = RECOMMENDED. Positive outcome = actually scored.
  TP = recommended & scored   FP = recommended & missed   FN = not-recommended & scored

Runs on YOUR machine. Set the key for the shortlisted model (gpt-4o-mini -> OPENAI_API_KEY):
    pip install openpyxl
    $env:OPENAI_API_KEY="sk-..."
    python backtest_advanced.py

NOTE: many LLM calls (approaches x matches, two-agent doubles it). Set LIMIT small to test.
"""
import os, re, json, time
import penalty_app_server as app
import llm_insights

THRESH = 60          # suitability >= THRESH counts as "recommended"
LIMIT = 200          # all matches; set e.g. 5 to test
DELAY = 1.2          # seconds between calls (raise if you still hit rate limits)
OUT = "backtest_advanced_results.xlsx"

# ------------------------------------------------------------------ LLM helpers
def _client():
    name, key, base, model = llm_insights._provider()
    if not name:
        raise SystemExit("No LLM key set in this terminal.")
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
    # retry with exponential backoff on rate-limit / transient errors
    last = None
    for attempt in range(6):
        try:
            try:
                r = call("low")
            except Exception:
                r = call(None)             # model doesn't accept reasoning_effort
            m = r.choices[0].message
            return (m.content or "").strip() or (getattr(m, "reasoning", "") or "").strip()
        except Exception as e:
            last = e
            msg = str(e).lower()
            if "quota" in msg or "insufficient" in msg or "billing" in msg:
                raise SystemExit(
                    "\nThis key has NO credits/quota (insufficient_quota) — not a throughput "
                    "limit. Retrying won't help.\nFix: add billing at platform.openai.com, OR "
                    "run with a different provider key (Groq/Anthropic) — the script auto-detects it.")
            if "rate" in msg or "429" in msg or "overload" in msg or "timeout" in msg:
                wait = min(60, 5 * (2 ** attempt))   # 5,10,20,40,60,60s
                print(f"     rate-limited, waiting {wait}s (attempt {attempt+1}/6)...")
                time.sleep(wait); continue
            raise
    raise last

def _json(txt):
    core = txt[txt.find("{"): txt.rfind("}") + 1]
    try:
        return json.loads(core)
    except Exception:
        return {}

def _get(d, name):
    if name in d: return d[name]
    low = {str(k).lower(): v for k, v in d.items()}
    if name.lower() in low: return low[name.lower()]
    sur = name.split()[-1].lower()
    for k, v in d.items():
        if str(k).split()[-1].lower() == sur:
            return v
    return None

# ------------------------------------------------------------------ commentary scope
def last20(commentary):
    """Lines in minutes 100-120 (the last 20 minutes before a 120' finish)."""
    out = []
    for ln in commentary.split("\n"):
        m = re.match(r"\[(\d+)", ln)
        if m and 100 <= int(m.group(1)) <= 120:
            out.append(ln)
        elif ln.startswith("[AET]") or ln.startswith("["):
            if "AET" in ln:
                out.append(ln)
    head = "\n".join(commentary.split("\n")[:8])   # keep the header/context block
    return head + "\n...\n" + "\n".join(out) + "\n"

# ------------------------------------------------------------------ approaches
# each returns {name: {"rec": bool, "score": float}}
def ap_sentiment(client, model, commentary, names):
    listing = ", ".join(names)
    p = ("Rate each listed footballer's PENALTY-TAKING suitability 0-100 using your knowledge "
         "of their real penalty record plus the commentary. JSON name->integer.\n\nPlayers: "
         + listing + "\n\nCommentary:\n" + commentary[:3000])
    d = _json(_chat(client, model, p))
    out = {}
    for n in names:
        v = _get(d, n)
        try: s = float(v)
        except Exception: s = 50.0
        out[n] = {"rec": s >= THRESH, "score": s}
    return out

def ap_recommend(client, model, commentary, names):
    listing = ", ".join(names)
    p = ("For each listed footballer, would you RECOMMEND them to take a penalty in a shootout, "
         "based on this match and your knowledge? Reply JSON mapping each name to "
         '{"recommend": true/false, "confidence": 0-100}.\n\nPlayers: '
         + listing + "\n\nCommentary:\n" + commentary[:3000])
    d = _json(_chat(client, model, p))
    out = {}
    for n in names:
        v = _get(d, n) or {}
        rec = bool(v.get("recommend")) if isinstance(v, dict) else False
        try: conf = float(v.get("confidence", 50)) if isinstance(v, dict) else 50.0
        except Exception: conf = 50.0
        out[n] = {"rec": rec, "score": conf}
    return out

def _summaries(client, model, commentary, names):
    listing = ", ".join(names)
    p = ("Summarise each listed player's performance in this match in one short sentence, "
         "from the commentary. JSON mapping each name to a string.\n\nPlayers: "
         + listing + "\n\nCommentary:\n" + commentary[:3500])
    d = _json(_chat(client, model, p, max_tokens=1800))
    return {n: str(_get(d, n) or "") for n in names}

def ap_twoagent_sentiment(client, model, commentary, names):
    summ = _summaries(client, model, commentary, names)
    block = "\n".join(f"- {n}: {summ[n]}" for n in names)
    p = ("Based ONLY on these performance summaries plus your knowledge of each player, rate "
         "each one's penalty-taking suitability 0-100. JSON name->integer.\n\n" + block)
    d = _json(_chat(client, model, p))
    out = {}
    for n in names:
        try: s = float(_get(d, n))
        except Exception: s = 50.0
        out[n] = {"rec": s >= THRESH, "score": s}
    return out

def ap_twoagent_recommend(client, model, commentary, names):
    summ = _summaries(client, model, commentary, names)
    block = "\n".join(f"- {n}: {summ[n]}" for n in names)
    p = ("Based on these performance summaries, should each player be allowed to take a penalty "
         "in a shootout? Give a decision, a confidence and a short reason. JSON mapping each name "
         'to {"recommend": true/false, "confidence": 0-100, "reason": "..."}.\n\n' + block)
    d = _json(_chat(client, model, p))
    out = {}
    for n in names:
        v = _get(d, n) or {}
        rec = bool(v.get("recommend")) if isinstance(v, dict) else False
        try: conf = float(v.get("confidence", 50)) if isinstance(v, dict) else 50.0
        except Exception: conf = 50.0
        out[n] = {"rec": rec, "score": conf}
    return out

APPROACHES = [
    ("sentiment_full",          ap_sentiment,          "full"),
    ("sentiment_last20",        ap_sentiment,          "last20"),
    ("recommend_full",          ap_recommend,          "full"),
    ("recommend_last20",        ap_recommend,          "last20"),
    ("2agent_sentiment_full",   ap_twoagent_sentiment, "full"),
    ("2agent_sentiment_last20", ap_twoagent_sentiment, "last20"),
    ("2agent_recommend_full",   ap_twoagent_recommend, "full"),
    ("2agent_recommend_last20", ap_twoagent_recommend, "last20"),
]

# ------------------------------------------------------------------ run
def tournament(comp):
    return re.sub(r"\s*\d{4}.*$", "", comp or "").strip() or "Other"

def collect():
    seen, out = set(), []
    for m in app.db_list_matches():
        if m["match_id"] in seen: continue
        seen.add(m["match_id"]); out.append(m)
    return out

def prf(tp, fp, fn):
    P = tp / (tp + fp) if (tp + fp) else None
    R = tp / (tp + fn) if (tp + fn) else None
    F = (2 * P * R / (P + R)) if (P and R and (P + R) > 0) else (0.0 if P is not None and R is not None else None)
    pc = lambda x: round(100 * x) if x is not None else None
    return pc(P), pc(R), pc(F)

def main():
    client, model, prov = _client()
    print(f"Shortlisted model: {model}  (provider {prov})")
    matches = collect()[:LIMIT]
    print("Matches:", len(matches))

    # agg[approach] = {"tp":..,"fp":..,"fn":..,"s":scored,"m":missed}
    # byt[approach][tournament] = same dict
    agg = {a: dict(tp=0, fp=0, fn=0, s=0, m=0) for a, _, _ in APPROACHES}
    byt = {a: {} for a, _, _ in APPROACHES}

    for label, func, scope in APPROACHES:
        print("\n=== approach:", label, "===")
        for i, mobj in enumerate(matches, 1):
            mid = mobj["match_id"]; tn = tournament(mobj.get("competition"))
            full = app.db_commentary_0_120(mid)
            outcomes = app.db_actual_outcomes(mid)
            if not full or not outcomes:
                continue
            commentary = full if scope == "full" else last20(full)
            names = list(outcomes.keys())
            try:
                pred = func(client, model, commentary, names)
            except Exception as e:
                print(f"  [{i}] {mid} ERROR {type(e).__name__}"); time.sleep(DELAY); continue
            btn = byt[label].setdefault(tn, dict(tp=0, fp=0, fn=0, s=0, m=0))
            for n in names:
                scored = outcomes[n] == "scored"
                rec = pred.get(n, {}).get("rec", False)
                for bucket in (agg[label], btn):
                    if scored: bucket["s"] += 1
                    else:      bucket["m"] += 1
                    if rec and scored: bucket["tp"] += 1
                    elif rec and not scored: bucket["fp"] += 1
                    elif (not rec) and scored: bucket["fn"] += 1
            print(f"  [{i}/{len(matches)}] {mid}")
            time.sleep(DELAY)

    # ---------------- write Excel ----------------
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    NAVY = "1F3A5F"; sd = Side(style="thin", color="BFBFBF"); bd = Border(sd, sd, sd, sd)
    def style_header(ws, n):
        for j in range(1, n + 1):
            c = ws.cell(1, j); c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=NAVY); c.border = bd
            c.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = 15

    ws = wb.active; ws.title = "Summary"
    ws.append(["Approach", "Model", "Precision %", "Recall %", "F1 %",
               "Total obs", "Scored (1)", "Missed (0)"])
    for label, _, _ in APPROACHES:
        a = agg[label]; P, R, F = prf(a["tp"], a["fp"], a["fn"])
        ws.append([label, model, P, R, F, a["s"] + a["m"], a["s"], a["m"]])
    style_header(ws, 8); ws.column_dimensions["A"].width = 26; ws.column_dimensions["B"].width = 16

    ws2 = wb.create_sheet("By tournament")
    ws2.append(["Approach", "Tournament", "Precision %", "Recall %", "F1 %",
                "Total obs", "Scored (1)", "Missed (0)"])
    for label, _, _ in APPROACHES:
        for tn in sorted(byt[label]):
            b = byt[label][tn]; P, R, F = prf(b["tp"], b["fp"], b["fn"])
            ws2.append([label, tn, P, R, F, b["s"] + b["m"], b["s"], b["m"]])
    style_header(ws2, 8); ws2.column_dimensions["A"].width = 26; ws2.column_dimensions["B"].width = 26

    wb.save(OUT)
    print("\nSaved", OUT)
    print("\nSUMMARY")
    for label, _, _ in APPROACHES:
        a = agg[label]; P, R, F = prf(a["tp"], a["fp"], a["fn"])
        print(f"  {label:26s} P={P} R={R} F1={F}  obs={a['s']+a['m']} (1={a['s']} 0={a['m']})")

if __name__ == "__main__":
    main()
