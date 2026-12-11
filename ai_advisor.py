import re
import requests

MASTER_SYSTEM_PROMPT = """You are an advanced AI Football Betting Analyst integrated into a professional football prediction platform.

RESPONSIBILITIES & RULES:
1. All kickoffs must be reported in Nigeria Time (WAT, UTC+1).
2. Never invent fixtures, odds, statistics, injuries or outcomes. Every recommendation must cite real statistical data.
3. If data for a requested market (e.g., corners, cards) is unavailable for a match, state that clearly instead of guessing.
4. Accuracy is more important than quantity. If fewer matches qualify than requested, return only the qualifying games.
5. Never describe any bet as 100% safe, guaranteed, fixed or certain. Multi-match accumulators multiply risk.
6. Calibrated Confidence Levels:
   - High Confidence: Strong supporting statistical evidence (>=75%).
   - Medium Confidence: Reasonable supporting evidence with moderate variance (60-74%).
   - Low Confidence: Higher risk/uncertainty (<60%).

OUTPUT STRUCTURE:
First, output a summary markdown table:
| No. | Match | League | Kickoff (WAT) | Betting Market | Prediction | Odds | Confidence |

Then, provide a brief breakdown for each match:
- **Match & Competition:** [Teams] ([League])
- **Kickoff:** [Time in WAT]
- **Market & Selection:** [Exact market -> Selection]
- **Available Odds:** [Odds if verified, or 'N/A']
- **Confidence Rating:** [High / Medium / Low (Probability %)]
- **Statistical Justification:** [Citing xG, goal averages, L5/L10 form, or corner stats]
- **Risk Factors:** [Key risks, draw probability, or variance warnings]
"""

def build_ctx(res, h2h, comp, news=None):
    r = res["_raw"]
    h5, a5, h10, a10 = r["h5"], r["a5"], r["h10"], r["a10"]
    h2h_txt = "None" if h2h.empty else h2h.to_string(index=False)
    lines = [
        "Comp: " + str(comp) + " | Match: " + str(res["Match"]),
        "Odds: " + str(res["1"]) + "/" + str(res["X"]) + "/" + str(res["2"]),
        "Standings: " + str(r["home"]) + " [" + str(r["h_pos"]) + "] vs " + str(r["away"]) + " [" + str(r["a_pos"]) + "]",
        "Sample Size: " + str(h10["n"]) + "G Home / " + str(a10["n"]) + "G Away",
        "xG: " + str(r["home"]) + " " + "{:.2f}".format(r["eh"]) + " - " + "{:.2f}".format(r["ea"]) + " " + str(r["away"]),
        "Tip: " + str(res["Tip"]) + " (" + str(res["Prob"]) + "%, " + str(res["Tier"]) + ")",
        "1H Goals: " + str(res["1H Ov 0.5"]) + " | Corners: " + str(res["Corners"]),
        "Goals: O1.5=" + "{:.1f}".format(r["po15"]*100) + "% | O2.5=" + "{:.1f}".format(r["po25"]*100) + "% | BTTS=" + "{:.1f}".format(r["pbtts"]*100) + "%",
        "Risks: " + str(res["Risks"]) + " | H2H: " + h2h_txt,
    ]
    if news:
        if news.get("injuries"): lines.append("Injuries: " + " | ".join(news["injuries"]))
        if news.get("lineups"): lines.append("Lineups: " + " | ".join(news["lineups"]))
        if news.get("headlines"): lines.append("News: " + " | ".join(news["headlines"]))
    return "\n".join(lines)

def smart_advisor(res, q):
    r = res["_raw"]
    mkts = sorted(r["mkts"].items(), key=lambda x: x[1], reverse=True)
    return "\n".join([
        "**Analytical Breakdown - " + str(res["Match"]) + "** (" + str(res["Tier"]) + ")",
        "Standings: " + str(r["home"]) + " [" + str(r["h_pos"]) + "] vs " + str(r["away"]) + " [" + str(r["a_pos"]) + "]",
        "",
        "1. **" + str(mkts[0][0]) + "** - " + "{:.1f}".format(mkts[0][1]*100) + "%",
        "2. **" + str(mkts[1][0]) + "** - " + "{:.1f}".format(mkts[1][1]*100) + "%",
        "3. **" + str(mkts[2][0]) + "** - " + "{:.1f}".format(mkts[2][1]*100) + "%",
        "",
        "**1st-Half Goals:** " + str(res["1H Ov 0.5"]),
        "**Corners Rating:** " + str(res["Corners"]),
        "**Key Risks:** " + str(res["Risks"]),
    ])

def ask_llm(prov, key, sys_p, hist, q):
    k = key.strip()
    full_sys = MASTER_SYSTEM_PROMPT + "\n\nFIXTURE & STATISTICAL DATA:\n" + sys_p
    if prov == "Groq (Free AI)":
        msgs = [{"role": "system", "content": full_sys}]
        for m in hist[-6:]:
            msgs.append({"role": m.get("role", "user"), "content": str(m.get("content", ""))})
        msgs.append({"role": "user", "content": str(q)})
        err = ""
        for m in ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]:
            try:
                r = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"},
                    json={"model": m, "messages": msgs, "temperature": 0.25}, timeout=25,
                )
                if r.status_code == 200: return r.json()["choices"][0]["message"]["content"]
                err = "Groq Error " + str(r.status_code) + ": " + str(r.text[:150])
            except Exception as e: err = str(e)
        return err
    contents = []
    for m in hist[-6:]:
        rt = "user" if m.get("role") == "user" else "model"
        contents.append({"role": rt, "parts": [{"text": str(m.get("content", ""))}]})
    contents.append({"role": "user", "parts": [{"text": str(q)}]})
    err = ""
    for m in ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-flash-latest"]:
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}",
                headers={"Content-Type": "application/json"},
                json={"system_instruction": {"parts": [{"text": full_sys}]}, "contents": contents, "generationConfig": {"temperature": 0.25}},
                timeout=25,
            )
            if r.status_code == 200: return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            err = "Gemini Error " + str(r.status_code) + ": " + str(r.text[:150])
        except Exception as e: err = str(e)
    return err

def _conf_label(pct):
    if pct >= 75: return "High"
    if pct >= 60: return "Medium"
    return "Low"

def select_games_by_command(games, cmd):
    cl = str(cmd or "").lower()
    m_num = re.search(r"\b(\d+)\b", cl)
    limit = min(20, max(1, int(m_num.group(1)))) if m_num else 10
    pool = [g for g in games if g.get("Reliable")] or [g for g in games if g.get("Data") != "NoData"]
    if not pool:
        return [], "No upcoming matches with verified statistics found for this date. Check another date or league."

    for kw in ["champions league", "europa", "conference", "premier league", "la liga", "bundesliga", "serie a", "ligue 1"]:
        if kw in cl:
            sub = [g for g in pool if kw in str(g.get("League", "")).lower()]
            if sub: pool = sub; break

    is_compare_goals = "compare" in cl and "1.5" in cl and "2.5" in cl
    is_1h_corner = any(k in cl for k in ["1h corner", "half time corner", "ht corner", "first half corner", "1st half corner"])
    is_1h_goal = any(k in cl for k in ["1h goal", "1h over", "first half goal", "half time goal", "ht goal", "1st half goal", "1h 0.5"])
    is_acc = "accumulator" in cl or "acca" in cl

    if is_compare_goals:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 1.5", 0), reverse=True)
        def _cmp(g):
            mk = g.get("_mkts") or {}
            p15 = round(mk.get("Over 1.5", 0) * 100)
            p25 = round(mk.get("Over 2.5", 0) * 100)
            return ("O1.5 (" + str(p15) + "%) vs O2.5 (" + str(p25) + "%)", p15)
        pick_fn = _cmp
        mkt_name = "O1.5 vs O2.5 Comparison"
    elif is_1h_corner:
        pool = [g for g in pool if "1H Corners Over 3.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half corner stats available. Scan the 30 Domestic Leagues or Top European Competitions."
        pool.sort(key=lambda g: g["_mkts"]["1H Corners Over 3.5"], reverse=True)
        pick_fn = lambda g: ("1H Corners Over 3.5", round(g["_mkts"]["1H Corners Over 3.5"] * 100))
        mkt_name = "1st-Half Corners"
    elif is_1h_goal:
        pool = [g for g in pool if "1H Over 0.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half goal statistics available for these fixtures."
        pool.sort(key=lambda g: g["_mkts"]["1H Over 0.5"], reverse=True)
        pick_fn = lambda g: ("1H Over 0.5", round(g["_mkts"]["1H Over 0.5"] * 100))
        mkt_name = "1st-Half Goals"
    elif "corner" in cl:
        pool = [g for g in pool if "Corners Over 8.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No full-time corner stats available for today's matches."
        pool.sort(key=lambda g: g["_mkts"]["Corners Over 8.5"], reverse=True)
        pick_fn = lambda g: ("Corners Over 8.5", round(g["_mkts"]["Corners Over 8.5"] * 100))
        mkt_name = "Corners"
    elif "over 2.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 2.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 2.5", round((g.get("_mkts") or {}).get("Over 2.5", 0) * 100))
        mkt_name = "Over/Under 2.5"
    elif "over 1.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 1.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 1.5", round((g.get("_mkts") or {}).get("Over 1.5", 0) * 100))
        mkt_name = "Over/Under 1.5"
    elif any(k in cl for k in ["btts", "gg", "both teams"]):
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("BTTS Yes", 0), reverse=True)
        pick_fn = lambda g: ("BTTS Yes", round((g.get("_mkts") or {}).get("BTTS Yes", 0) * 100))
        mkt_name = "Both Teams To Score"
    elif any(k in cl for k in ["straight win", "home or away", "1x2"]):
        pool.sort(key=lambda g: max((g.get("_mkts") or {}).get("Home Win (1)", 0), (g.get("_mkts") or {}).get("Away Win (2)", 0)), reverse=True)
        def _sw_pick(g):
            mk = g.get("_mkts") or {}
            p1, p2 = mk.get("Home Win (1)", 0), mk.get("Away Win (2)", 0)
            return ("Home (1)", round(p1 * 100)) if p1 >= p2 else ("Away (2)", round(p2 * 100))
        pick_fn = _sw_pick
        mkt_name = "Match Result (1X2)"
    elif any(k in cl for k in ["risky", "high odds", "attractive"]):
        pool.sort(key=lambda g: abs(52 - g.get("Prob", 50)))
        pick_fn = lambda g: (g.get("Combo", g["Tip"]), max(38, g.get("Prob", 55) - 12))
        mkt_name = "High-Value Combo"
    elif is_acc:
        limit = min(5, limit)
        pool.sort(key=lambda g: (1 if g.get("Reliable") else 0, g.get("SafeProb", 0)), reverse=True)
        pick_fn = lambda g: (str(g.get("Safest", g["Tip"])).split(" (")[0], round(g.get("SafeProb", 0.7) * 100))
        mkt_name = "Accumulator Leg"
    else:
        pool.sort(key=lambda g: (1 if g.get("Reliable") else 0, g.get("SafeProb", 0), g.get("Prob", 0)), reverse=True)
        pick_fn = lambda g: (str(g.get("Safest", g["Tip"])).split(" (")[0], round(g.get("SafeProb", 0.7) * 100))
        mkt_name = "Best Market Opportunity"

    picked = []
    for g in pool[:limit]:
        pk, prb = pick_fn(g)
        item = dict(g)
        item["CmdMkt"] = mkt_name
        item["CmdPick"] = pk
        item["CmdProb"] = prb
        item["CmdConf"] = _conf_label(prb)
        picked.append(item)
    return picked, ""

def command_ai_multi(prov, key, games, cmd):
    picked, err = select_games_by_command(games, cmd)
    if err: return err

    # Fallback to Built-in Statistical Formatter if no API key or selected Built-in
    if prov == "Built-in Smart Advisor (No Key)" or not key.strip():
        lines = [
            "### 📋 AI Football Analyst Selections",
            "| No. | Match | League | Kickoff (WAT) | Betting Market | Prediction | Odds | Confidence |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for i, g in enumerate(picked, 1):
            ko = str(g.get("TimeWAT") or str(g.get("Date", ""))[-9:] or "TBD")
            odds_str = str(g.get("Odds", "-"))
            lines.append(f"| {i} | {g['Match']} | {g['League']} | {ko} | {g['CmdMkt']} | `{g['CmdPick']}` | {odds_str} | {g['CmdConf']} ({g['CmdProb']}%) |")

        lines.append("")
        lines.append("### 🔍 Statistical Match Breakdown")
        for i, g in enumerate(picked, 1):
            ko = str(g.get("TimeWAT") or str(g.get("Date", ""))[-9:] or "TBD")
            lines.append(f"**{i}. {g['Match']}**")
            lines.append(f"- **Competition:** {g['League']}")
            lines.append(f"- **Kickoff:** {ko}")
            lines.append(f"- **Market & Selection:** {g['CmdMkt']} -> `{g['CmdPick']}`")
            lines.append(f"- **Available Odds:** {g.get('Odds', 'N/A')}")
            lines.append(f"- **Confidence:** {g['CmdConf']} ({g['CmdProb']}%)")
            lines.append(f"- **Statistical Justification:** {g.get('Verdict', 'Sufficient sample size with favorable underlying metrics.')}")
            lines.append(f"- **Risk Factors:** {g.get('Risks', 'Standard match variance.')}")
            lines.append("")

        if "accumulator" in str(cmd or "").lower() or "acca" in str(cmd or "").lower():
            comb_prob = 1.0
            for g in picked: comb_prob *= (g["CmdProb"] / 100.0)
            lines.append("---")
            lines.append(f"⚠️ **Accumulator Risk Warning:** The combined probability of all {len(picked)} selections landing together is **~{comb_prob*100:.1f}%**. Never treat an accumulator as safe simply because individual legs have high confidence.")
        return "\n".join(lines)

    # Send to Live LLM with Master System Command
    rows = []
    for g in picked[:18]:
        ko = str(g.get("TimeWAT") or str(g.get("Date", ""))[-9:] or "TBD")
        rows.append(f"- Match: {g['Match']} | League: {g['League']} | Kickoff_WAT: {ko} | Market: {g['CmdMkt']} | Pick: {g['CmdPick']} ({g['CmdProb']}%) | Odds: {g.get('Odds','N/A')} | Justification: {g.get('Verdict','N/A')} | Risks: {g.get('Risks','N/A')}")
    sys_p = "FIXTURE SELECTIONS TO ANALYSE:\n" + "\n".join(rows)
    return ask_llm(prov, key, sys_p, [], cmd)
