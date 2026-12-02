"""
Precision / Recall / F1 backtest for the penalty-taker model.

Treats RECOMMENDED as the positive prediction and "actually scored" as the positive
outcome:
    Precision = TP/(TP+FP)   Recall = TP/(TP+FN)   F1 = 2PR/(P+R)
Per-match values are listed; the OVERALL row pools TP/FP/FN across all matches
(the correct way to aggregate F1).

Runs on YOUR machine with your key set (whichever provider). Run once per provider.
    $env:ANTHROPIC_API_KEY="sk-ant-..."     # or OPENAI_API_KEY / GROQ_API_KEY
    python backtest_prf.py

Edit MODELS to the ids of the provider whose key is set:
    Anthropic: ["claude-opus-5","claude-sonnet-5","claude-haiku-4-5-20251001"]
    OpenAI:    ["gpt-4o","gpt-4o-mini"]
    Groq:      ["openai/gpt-oss-20b","openai/gpt-oss-120b"]
"""
import os, time, re
import penalty_app_server as app
import llm_insights

def tournament(comp):
    return re.sub(r"\s*\d{4}.*$", "", comp or "").strip() or "Other"

MODELS = []          # empty = auto-pick a default set for the detected provider (below)
DEFAULTS = {
    "anthropic": ["claude-opus-5", "claude-sonnet-5", "claude-haiku-4-5-20251001"],
    "openai":    ["gpt-4o", "gpt-4o-mini"],
    "groq":      ["openai/gpt-oss-20b", "openai/gpt-oss-120b"],
}
LIMIT = 200          # all matches
DELAY = 0.3

def collect():
    seen, out = set(), []
    for m in app.db_list_matches():
        if m["match_id"] in seen:
            continue
        seen.add(m["match_id"]); out.append(m)
    return out

def env_for(prov):
    return {"anthropic": "ANTHROPIC_MODEL", "openai": "OPENAI_MODEL",
            "groq": "GROQ_MODEL"}.get(prov)

def main():
    prov = llm_insights._provider()[0]
    if not prov:
        print("No LLM key set in this terminal. Set one and rerun."); return
    models = MODELS or DEFAULTS.get(prov) or [llm_insights._provider()[3]]
    envvar = env_for(prov)
    matches = collect()[:LIMIT]
    print("Provider:", prov, "| models:", models, "| matches:", len(matches))

    # per model: per-match rows + pooled counts
    per_match = {}       # mid -> {model: (prec,rec,f1)}
    pooled = {m: {"tp": 0, "fp": 0, "fn": 0, "s": 0, "m": 0} for m in models}
    byt = {m: {} for m in models}        # model -> tournament -> counts
    details = {}
    for m in matches:
        details[m["match_id"]] = (m.get("competition"), m.get("stage"),
                                  m["home_team"], m["away_team"])

    for label in models:
        if envvar:
            os.environ[envvar] = label
        print("\n=== model:", label, "===")
        for i, m in enumerate(matches, 1):
            mid = m["match_id"]
            commentary = app.db_commentary_0_120(mid)
            outcomes = app.db_actual_outcomes(mid)
            if not commentary or not outcomes:
                continue
            try:
                d = app.analyze_penalty(commentary, db_outcomes=outcomes, pen_model="llm",
                                        force_players=list(outcomes.keys()))
                ev = d["evaluation"]
            except Exception as e:
                print(f"  [{i}] {mid} ERROR {type(e).__name__}"); continue
            per_match.setdefault(mid, {})[label] = (ev.get("precision"), ev.get("recall"), ev.get("f1"))
            ns = len(ev.get("scorers") or []); nm = len(ev.get("missers") or [])
            tn = tournament(m.get("competition"))
            b = byt[label].setdefault(tn, {"tp": 0, "fp": 0, "fn": 0, "s": 0, "m": 0})
            for bucket in (pooled[label], b):
                bucket["tp"] += ev.get("tp") or 0
                bucket["fp"] += ev.get("fp") or 0
                bucket["fn"] += ev.get("fn") or 0
                bucket["s"] += ns; bucket["m"] += nm
            print(f"  [{i}/{len(matches)}] {mid}: P={ev.get('precision')} R={ev.get('recall')} F1={ev.get('f1')}")
            time.sleep(DELAY)

    # pooled overall
    overall = {}
    for label in models:
        tp, fp, fn = pooled[label]["tp"], pooled[label]["fp"], pooled[label]["fn"]
        P = tp / (tp + fp) if (tp + fp) else None
        R = tp / (tp + fn) if (tp + fn) else None
        F = (2 * P * R / (P + R)) if (P and R and (P + R) > 0) else (0.0 if P is not None and R is not None else None)
        overall[label] = (round(100 * P) if P is not None else None,
                          round(100 * R) if R is not None else None,
                          round(100 * F) if F is not None else None)
    print("\n" + "=" * 60)
    for label in models:
        p, r, f = overall[label]
        print(f"OVERALL {label:34s} Precision={p}%  Recall={r}%  F1={f}%")
    print("=" * 60)

    # write Excel
    headers = ["match_id", "competition", "stage", "home", "away"]
    for label in models:
        headers += [f"{label} precision %", f"{label} recall %", f"{label} F1 %"]
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        wb = Workbook(); ws = wb.active; ws.title = f"PRF_{prov}"
        ws.append([h.replace("_", " ") for h in headers])
        for mid, det in details.items():
            row = [mid, det[0], det[1], det[2], det[3]]
            for label in models:
                pr = per_match.get(mid, {}).get(label, (None, None, None))
                row += [pr[0], pr[1], pr[2]]
            ws.append(row)
        ws.append([])
        orow = ["OVERALL (pooled)", "", "", "", ""]
        for label in models:
            orow += list(overall[label])
        ws.append(orow)
        sd = Side(style="thin", color="BFBFBF"); bd = Border(sd, sd, sd, sd)
        for j, _ in enumerate(headers, 1):
            c = ws.cell(1, j); c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3A5F"); c.border = bd
            c.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = 14
        ws.column_dimensions["A"].width = 22; ws.column_dimensions["B"].width = 22
        ws.freeze_panes = "F2"

        def prf(c):
            P = c["tp"]/(c["tp"]+c["fp"]) if (c["tp"]+c["fp"]) else None
            R = c["tp"]/(c["tp"]+c["fn"]) if (c["tp"]+c["fn"]) else None
            F = (2*P*R/(P+R)) if (P and R and (P+R) > 0) else (0.0 if P is not None and R is not None else None)
            pc = lambda x: round(100*x) if x is not None else None
            return pc(P), pc(R), pc(F)

        # Summary sheet with observation counts (step 3)
        sm = wb.create_sheet("Summary")
        sm.append(["Model", "Precision %", "Recall %", "F1 %", "Total obs", "Scored (1)", "Missed (0)"])
        for label in models:
            P, R, F = prf(pooled[label])
            sm.append([label, P, R, F, pooled[label]["s"] + pooled[label]["m"],
                       pooled[label]["s"], pooled[label]["m"]])

        # By-tournament sheet (step 4)
        bt = wb.create_sheet("By tournament")
        bt.append(["Model", "Tournament", "Precision %", "Recall %", "F1 %",
                   "Total obs", "Scored (1)", "Missed (0)"])
        for label in models:
            for tn in sorted(byt[label]):
                c = byt[label][tn]; P, R, F = prf(c)
                bt.append([label, tn, P, R, F, c["s"] + c["m"], c["s"], c["m"]])
        for sheet, ncol in ((sm, 7), (bt, 8)):
            for j in range(1, ncol + 1):
                cc = sheet.cell(1, j); cc.font = Font(bold=True, color="FFFFFF")
                cc.fill = PatternFill("solid", fgColor="1F3A5F"); cc.border = bd
                cc.alignment = Alignment(horizontal="center", wrap_text=True)
                sheet.column_dimensions[get_column_letter(j)].width = 14
            sheet.column_dimensions["A"].width = 28; sheet.column_dimensions["B"].width = 24

        out = f"backtest_prf_{prov}.xlsx"; wb.save(out); print("Saved", out)
    except ImportError:
        print("openpyxl missing -> pip install openpyxl")

if __name__ == "__main__":
    main()
