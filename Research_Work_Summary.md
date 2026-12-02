# GenAI Football — Summary of Research Work Done

*AI-assisted analysis of football commentary and video for grassroots and Indian football (ISL / I-League), with a focus on penalty-shootout taker selection, scouting, and player development.*

## Research aim

The project investigates whether natural-language processing of match commentary (and optionally video footage) can reproduce the judgements a coach or scout makes — specifically: which players are reliable penalty-shootout takers, which prospects are worth signing, and where each player needs to improve. The wider research question is which sentiment/decision strategy does this best, motivating a comparison study of a rule-based baseline against transformer and large-language-model approaches.

## System built

A working Flask web application (`penalty_app_server.py`) turns commentary or transcripts into coach-ready decisions across five tools. The **Penalty Selector** ranks the best shootout takers from the commentary the user enters, using a dedicated line-level penalty scorer that weights what a player did with their actual penalty far above open-play mentions, with an LLM check that filters out non-player strings and looks up each player's known penalty history. **Scouting** builds a role-based shortlist (ST / W / CM / CB / FB / GK) with SIGN / MONITOR / DEVELOP / PASS verdicts. The **Improvement Plan** converts each player's weaknesses into targeted drills. A **Development Lab** and **Match Simulator** provide minute-by-minute event analysis and coaching suggestions. A **Transcribe** tool uses Whisper for multilingual (Hindi / Bengali / Tamil / English) audio and video.

The NLP layer combines regex + roster player detection, sentiment scoring (an offline lexicon analyzer or a RoBERTa/BERT transformer), and extraction of eleven football attributes. Cross-continent coaching insight and player verification are provided by an LLM layer (Groq / OpenAI, with an offline fallback).

## Sentiment / decision strategies

Three strategies are set up for a like-for-like comparison. **Strategy 1** is the current offline lexicon rule-based scorer (fast, transparent, offline) used as the control. **Strategy 2** is a fine-tuned transformer (`cardiffnlp/twitter-roberta-base-sentiment`) for contextual sentiment. **Strategy 3** is an LLM (Llama-3.3-70B via Groq or GPT) that adds reasoning and real penalty-history knowledge. The comparison across accuracy, precision@K, F1, and rank correlation is the next research phase.

## Datasets collected

Real and reconstructed match transcripts are stored as text, including PSG–Arsenal, real ISL and I-League matches with rosters, the Croatia–Brazil 2022 World Cup quarter-final (full match and shootout), and the Germany–Paraguay 2026 shootout. A validation ground-truth set covers fourteen real Indian prospects. A structured collection plan (`GenAI_Football_Plan_Simple.xlsx`) lists activities and a match-collection sheet spanning club, league, cup, World Cup and other FIFA tournaments, with sources named (ESPN, FIFA.com, confederation sites, Wikipedia, Transfermarkt, Flashscore, BBC/Sky, RSSSF, YouTube).

## Validation results

The scouting engine was backtested against the ISL "Emerging Player of the League" winners (2014 to 2024-25) plus three graduates of the real Real Kashmir 1–2 Indian Arrows match (25 Apr 2022), using only paraphrased performance descriptions as input — the engine never saw the outcomes. On this set of fourteen players it achieved 100% role-classification accuracy, 100% recall of players who became India internationals, and precision@5 and precision@10 of 100%. Mean rating for internationals was 73.5 versus 40.4 for non-internationals — a separation of +33.1 points — with a Spearman rank correlation of +0.67 between rating and national call-up. The nine players who became internationals occupied the top nine rating slots. Limitations are stated honestly: the sample is small (n = 14), the input is paraphrased rather than raw live commentary, and national call-up is a proxy for talent rather than a perfect label.

## Academic write-up

A coursework deliverable (`Coursework_Research_Proposal_and_Literature_Review.docx`) contains a research proposal (Part A) and a literature review (Part B) with real academic citations, grounding the project in the sports-analytics and NLP literature.

## Next steps

Scale the dataset toward ~1,000 penalty-shootout matches across the sources above, complete the Strategy 2 and Strategy 3 builds, and run the three-way comparison study on a held-out test set split by match.

---

### Key files

| File | What it is |
|---|---|
| `Coursework_Research_Proposal_and_Literature_Review.docx` | Research proposal + literature review (academic write-up) |
| `validation/validation_report.md` | Real-world backtest of the scouting engine with metrics |
| `GenAI_Football_Plan_Simple.xlsx` | Two-step team plan: activities + dataset collection with sources |
| `penalty_app_server.py` | The full web application |
| `scouting_engine.py`, `llm_insights.py`, `match_simulator.py`, `development_sim.py` | Core analysis engines |
| `README.md`, `SETUP_GUIDE.md` | Overview and setup |
