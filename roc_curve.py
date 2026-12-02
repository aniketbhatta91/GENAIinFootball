"""
Build a ROC curve + AUC for the penalty-taker model.

It re-runs the prediction per match, collects every taker's suitability score and
whether they ACTUALLY scored (held-back), then plots the ROC curve and reports AUC.
AUC = probability the model ranks a random scorer above a random misser
(0.5 = no skill, 1.0 = perfect). This is the imbalance-robust accuracy measure.

Runs on YOUR machine with your LLM key set (whichever provider is configured).
    pip install matplotlib
    $env:ANTHROPIC_API_KEY="sk-ant-..."         # or OPENAI_API_KEY / GROQ_API_KEY
    python roc_curve.py

To test several models of the CURRENT provider on one chart, list their ids in MODELS.
"""
import os
import penalty_app_server as app
import llm_insights

# Model ids to plot (must belong to the provider whose key is set). Examples:
#   Anthropic: ["claude-haiku-4-5-20251001", "claude-sonnet-5", "claude-opus-5"]
#   OpenAI:    ["gpt-4o", "gpt-4o-mini"]
#   Groq:      ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]
MODELS = []          # empty = use the provider's current default model only

def include(comp):   # which matches to evaluate on (default: all)
    return True

def collect_matches():
    seen, out = set(), []
    for m in app.db_list_matches():
        if m["match_id"] in seen or not include(m.get("competition")):
            continue
        seen.add(m["match_id"]); out.append(m)
    return out

def per_taker(model_id):
    """Return list of (suitability_score, scored:1/0) over all takers with an outcome."""
    prov = llm_insights._provider()[0]
    envvar = {"anthropic": "ANTHROPIC_MODEL", "openai": "OPENAI_MODEL",
              "groq": "GROQ_MODEL"}.get(prov)
    if model_id and envvar:
        os.environ[envvar] = model_id
    pts = []
    matches = collect_matches()
    for i, m in enumerate(matches, 1):
        mid = m["match_id"]
        commentary = app.db_commentary_0_120(mid)
        outcomes = app.db_actual_outcomes(mid)
        if not commentary or not outcomes:
            continue
        try:
            d = app.analyze_penalty(commentary, db_outcomes=outcomes, pen_model="llm",
                                    force_players=list(outcomes.keys()))
        except Exception as e:
            print("  err", mid, type(e).__name__); continue
        for r in d["results"]:
            o = r.get("outcome")
            if o in ("scored", "missed"):
                pts.append((float(r["suitability"]), 1 if o == "scored" else 0))
        print(f"  [{i}/{len(matches)}] {mid}: cumulative takers={len(pts)}")
    return pts

def roc_and_auc(points):
    """Return (fpr_list, tpr_list, auc). points = [(score, label0/1), ...]."""
    pts = sorted(points, key=lambda x: x[0], reverse=True)
    P = sum(1 for _, y in pts if y == 1)
    N = sum(1 for _, y in pts if y == 0)
    if P == 0 or N == 0:
        return [0, 1], [0, 1], None
    # AUC via Mann-Whitney (average ranks for ties)
    ranked = sorted(points, key=lambda x: x[0])
    ranks = [0.0] * len(ranked); i = 0
    while i < len(ranked):
        j = i
        while j + 1 < len(ranked) and ranked[j + 1][0] == ranked[i][0]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            ranks[k] = avg
        i = j + 1
    sum_pos = sum(ranks[k] for k in range(len(ranked)) if ranked[k][1] == 1)
    auc = (sum_pos - P * (P + 1) / 2.0) / (P * N)
    # ROC curve points by sweeping threshold
    tp = fp = 0; fpr = [0.0]; tpr = [0.0]
    for score, y in pts:
        if y == 1: tp += 1
        else: fp += 1
        tpr.append(tp / P); fpr.append(fp / N)
    return fpr, tpr, auc

def main():
    prov = llm_insights._provider()[0]
    if not prov:
        print("No LLM key set in this terminal. Set one and rerun."); return
    models = MODELS or [llm_insights._provider()[3]]
    print("Provider:", prov, "| models:", models)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.figure(figsize=(7, 7))
    plt.plot([0, 1], [0, 1], "--", color="#999", label="No skill (AUC 0.50)")

    summary = []
    for model_id in models:
        print("Model:", model_id)
        pts = per_taker(model_id)
        fpr, tpr, auc = roc_and_auc(pts)
        label = f"{model_id}  (AUC {auc:.3f})" if auc is not None else model_id
        plt.plot(fpr, tpr, linewidth=2, label=label)
        summary.append((model_id, auc, len(pts)))
        print(f"   takers={len(pts)}  AUC={auc}")

    plt.xlabel("False Positive Rate"); plt.ylabel("True Positive Rate")
    plt.title("ROC — penalty-taker prediction")
    plt.legend(loc="lower right"); plt.grid(alpha=0.3)
    out = "roc_auc.png"; plt.savefig(out, dpi=150, bbox_inches="tight")
    print("=" * 60)
    for mid, auc, n in summary:
        print(f"{mid:34s} AUC={auc}  (n={n} takers)")
    print("Saved", out)

if __name__ == "__main__":
    main()
