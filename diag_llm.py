"""Reproduce the app's LLM penalty scoring with a realistic large input.
Run in the SAME terminal where GROQ_API_KEY is set:
    python diag_llm.py
Paste the whole output."""
import os
import llm_insights

print("provider:", llm_insights._provider()[0], "| model:", llm_insights._provider()[3])
print("=" * 60)

players = ["Messi", "Paredes", "Montiel", "Dybala", "Lautaro Martínez",
           "Mbappé", "Coman", "Tchouaméni", "Kolo Muani", "Griezmann",
           "Ramos", "Modrić"]
# long, ~120-line style commentary
lines = []
for mn in range(1, 121):
    p = players[mn % len(players)]
    lines.append(f"[{mn}'] {p} shows composure on the ball and forces a save.")
commentary = "\n".join(lines)

scores = llm_insights.penalty_scores(players, commentary)
print("penalty_scores returned", len(scores), "of", len(players), "players")
for k, v in scores.items():
    print(f"   {k:22s} {v}")
print("-" * 60)
if len(scores) >= max(1, len(players) // 2):
    print("RESULT: WORKING - restart the app in THIS terminal and pick LLM.")
else:
    print("RESULT: still empty. Paste this whole output so I can adjust further.")
print("=" * 60)
