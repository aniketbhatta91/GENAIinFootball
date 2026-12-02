"""
Fetch REAL ESPN ball-by-ball commentary for the matches in our dataset that have a
known ESPN gameId, and save each as real_commentary/<match_id>.txt.

Matches without a gameId here are simply skipped (as requested). The app
(penalty_app_server.db_commentary_0_120) automatically prefers these real files
over the reconstructed commentary, and still uses the held-out shootout as ground truth.

Run:
    pip install requests
    python fetch_real_commentary.py

To add more matches later, just add (match_id, gameId, league_slug) rows to GAMES.
League slugs: World Cup = fifa.world, Euro = uefa.euro, Copa America = conmebol.america,
Champions League = uefa.champions, etc.
"""
import os, requests

BASE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(BASE, "real_commentary")
os.makedirs(OUTDIR, exist_ok=True)

# (match_id in our dataset, ESPN gameId, league slug) — World Cup gameIds from the uploaded files
GAMES = [
    ("WC2026_R32_GER_PAR", "760489", "fifa.world"),
    ("WC2022_F_ARG_FRA",   "633850", "fifa.world"),
    ("WC2022_QF_CRO_BRA",  "633843", "fifa.world"),
    ("WC2022_R16_CRO_JPN", "633839", "fifa.world"),
    ("WC2022_R16_MAR_ESP", "633841", "fifa.world"),
    ("WC2022_QF_NED_ARG",  "633844", "fifa.world"),
    ("WC2018_R16_CRO_DEN", "498151", "fifa.world"),
    ("WC2018_R16_RUS_ESP", "498152", "fifa.world"),
    ("WC2018_R16_COL_ENG", "498147", "fifa.world"),
    ("WC2018_QF_RUS_CRO",  "498143", "fifa.world"),
    ("WC2014_R16_BRA_CHI", "383254", "fifa.world"),
    ("WC2014_R16_CRC_GRE", "383251", "fifa.world"),
    ("WC2014_QF_NED_CRC",  "383243", "fifa.world"),
    ("WC2010_QF_URU_GHA",  "264116", "fifa.world"),
    ("WC2010_R16_PAR_JPN", "264115", "fifa.world"),
    ("WC2006_QF_GER_ARG",  "191974", "fifa.world"),
    ("WC2006_QF_ENG_POR",  "191976", "fifa.world"),
    ("WC2006_R16_SUI_UKR", "191971", "fifa.world"),
    ("WC2002_R16_ESP_IRL", "48888",  "fifa.world"),
    ("WC2002_QF_KOR_ESP",  "48866",  "fifa.world"),
]

HEAD = {"User-Agent": "Mozilla/5.0"}

def fetch(mid, gid, league):
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league}/summary?event={gid}"
    r = requests.get(url, headers=HEAD, timeout=30)
    r.raise_for_status()
    data = r.json()
    comm = data.get("commentary") or []
    if not comm:
        return None
    # header from ESPN (team names + result)
    hdr = ""
    try:
        comp = data["header"]["competitions"][0]
        teams = comp["competitors"]
        a = teams[0]["team"]["displayName"]; b = teams[1]["team"]["displayName"]
        hdr = f"{a} vs {b}\n"
    except Exception:
        hdr = f"{mid}\n"
    lines = []
    for e in comm:
        t = (e.get("time") or {}).get("displayValue") or "0'"
        txt = (e.get("text") or "").strip()
        if txt:
            lines.append(f"[{t}] {txt}")
    body = "\n".join(lines)
    out = (f"REAL COMMENTARY — ESPN ball-by-ball (gameId {gid}). Actual players, events,\n"
           f"goals, cards and penalty shootout. Not reconstructed.\n"
           f"{hdr}" + "=" * 70 + "\n\n" + body + "\n")
    return out

def main():
    saved = skipped = 0
    for mid, gid, league in GAMES:
        try:
            out = fetch(mid, gid, league)
            if not out:
                print(f"SKIP  {mid}: no commentary available"); skipped += 1; continue
            with open(os.path.join(OUTDIR, mid + ".txt"), "w", encoding="utf-8") as f:
                f.write(out)
            print(f"SAVED {mid}  ({len(out)} chars)"); saved += 1
        except Exception as e:
            print(f"SKIP  {mid}: {type(e).__name__} {str(e)[:60]}"); skipped += 1
    print("=" * 50)
    print(f"Saved {saved} real transcripts, skipped {skipped}.")
    print("The app now serves these real transcripts for those matches automatically.")

if __name__ == "__main__":
    main()
