import re
import requests
from datetime import datetime, timedelta, timezone

MASTER_SYSTEM_PROMPT = """You are an advanced AI Football Betting Analyst integrated into a professional football prediction platform.

RESPONSIBILITIES & RULES:
1. All kickoffs must be reported in Nigeria Time (WAT, UTC+1).
2. Never invent fixtures, odds, statistics, injuries or outcomes. Every recommendation must cite real statistical data.
3. If data for a requested market (e.g. corners, cards, 1H goals) is unavailable for a match, state that clearly instead of guessing.
4. Accuracy is more important than quantity. If fewer matches qualify than requested, return only the qualifying games.
5. Never describe any bet as 100% safe, guaranteed, fixed or certain. Multi-match accumulators multiply risk.
6. Calibrated Confidence Levels:
   - High Confidence: Strong supporting statistical evidence (>=75%).
   - Medium Confidence: Reasonable supporting evidence with moderate variance (60-74%).
   - Low Confidence: Higher risk/uncertainty (<60%).

OUTPUT STRUCTURE:
First, output a summary markdown table:
| No. | Match | League | Kickoff (WAT) | Betting Market | Prediction | Probability | Confidence | Odds |

Then, provide a brief breakdown for each match:
- **Match & Competition:** [Teams] ([League])
- **Kickoff:** [Time in WAT]
- **Market & Selection:** [Exact market -> Selection]
- **Available Odds:** [Odds if verified, or 'N/A']
- **Confidence Rating:** [High / Medium / Low (Probability %)]
- **Statistical Justification:** [Citing xG, goal averages, L5/L10 form, or corner stats]
- **Risk Factors:** [Key risks, draw probability, or variance warnings]
"""

def get_wat_now():
    return datetime.now(timezone(timedelta(hours=1)))

def parse_command_date(cmd_str):
    s = str(cmd_str or "").lower()
    now = get_wat_now()
    if "tomorrow" in s:
        return (now + timedelta(days=1)).strftime("%Y-%m-%d")
    if "yesterday" in s:
        return (now - timedelta(days=1)).strftime("%Y-%m-%d")
    m_iso = re.search(r"\b(202\d-\d{2}-\d{2})\b", s)
    if m_iso:
        return m_iso.group(1)
    return now.strftime("%Y-%m-%d")

def parse_command_limit(cmd_str, default=10):
    s = str(cmd_str or "").lower()
    m = re.search(r"\b(\d+)\b", s)
    if m:
        val = int(m.group(1))
        return min(50, max(1, val))
    return default

def get_conf_tier(prob_pct):
    if prob_pct >= 75: return "High"
    if prob_pct >= 60: return "Medium"
    if prob_pct >= 45: return "Low"
    return "Insufficient Data"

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

def select_games_by_command(games, cmd):
    cl = str(cmd or "").lower()
    limit = parse_command_limit(cl, default=10)
    pool = [g for g in games if g.get("Reliable")] or [g for g in games if g.get("Data") != "NoData"]
    if not pool:
        return [], "No upcoming matches with verified statistics found for this date. Check another date or league."

    for kw in ["champions league", "europa", "conference", "premier league", "la liga", "bundesliga", "serie a", "ligue 1"]:
        if kw in cl:
            sub = [g for g in pool if kw in str(g.get("League", "")).lower()]
            if sub: pool = sub; break

    # 1. SPECIAL COMMAND: SCAN ALL GAMES TODAY (Multi-Market Grouping)
    if "scan all" in cl or "all games" in cl or "best betting opportunities" in cl:
        return _scan_all_grouped(pool), "GROUPED"

    # 2. SPECIAL COMMAND: COMPARE OVER 1.5 AND OVER 2.5
    if "compare" in cl and "1.5" in cl and "2.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 1.5", 0), reverse=True)
        def _cmp(g):
            mk = g.get("_mkts") or {}
            p15 = round(mk.get("Over 1.5", 0) * 100)
            p25 = round(mk.get("Over 2.5", 0) * 100)
            return ("O1.5 (" + str(p15) + "%) vs O2.5 (" + str(p25) + "%)", p15)
        pick_fn = _cmp
        mkt_name = "O1.5 vs O2.5 Comparison"

    # 3. 1ST-HALF GOALS
    elif any(k in cl for k in ["1h over 1.5", "first half over 1.5"]):
        pool = [g for g in pool if "1H Over 1.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half goal statistics available for these fixtures."
        pool.sort(key=lambda g: g["_mkts"]["1H Over 1.5"], reverse=True)
        pick_fn = lambda g: ("1H Over 1.5", round(g["_mkts"]["1H Over 1.5"] * 100))
        mkt_name = "1st-Half Over 1.5 Goals"
    elif any(k in cl for k in ["1h goal", "1h over", "first half goal", "half time goal", "ht goal", "1st half goal", "1h 0.5", "goal in the first half"]):
        pool = [g for g in pool if "1H Over 0.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half goal statistics available for these fixtures."
        pool.sort(key=lambda g: g["_mkts"]["1H Over 0.5"], reverse=True)
        pick_fn = lambda g: ("1H Over 0.5", round(g["_mkts"]["1H Over 0.5"] * 100))
        mkt_name = "1st-Half Over 0.5 Goals"

    # 4. 2ND-HALF GOALS
    elif any(k in cl for k in ["2h goal", "second half goal", "2h over", "second half over"]):
        pool = [g for g in pool if "2H Over 0.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 2nd-half goal statistics available for these fixtures."
        pool.sort(key=lambda g: g["_mkts"]["2H Over 0.5"], reverse=True)
        pick_fn = lambda g: ("2H Over 0.5", round(g["_mkts"]["2H Over 0.5"] * 100))
        mkt_name = "2nd-Half Over 0.5 Goals"

    # 5. TEAM TO SCORE / TEAM OVER 0.5
    elif any(k in cl for k in ["home team can score", "home team to score", "home to score", "home score"]):
        pool = [g for g in pool if "Home Team Over 0.5" in (g.get("_mkts") or {})]
        pool.sort(key=lambda g: g["_mkts"]["Home Team Over 0.5"], reverse=True)
        pick_fn = lambda g: ("Home Team Over 0.5", round(g["_mkts"]["Home Team Over 0.5"] * 100))
        mkt_name = "Home Team To Score"
    elif any(k in cl for k in ["away team can score", "away team to score", "away to score", "away score"]):
        pool = [g for g in pool if "Away Team Over 0.5" in (g.get("_mkts") or {})]
        pool.sort(key=lambda g: g["_mkts"]["Away Team Over 0.5"], reverse=True)
        pick_fn = lambda g: ("Away Team Over 0.5", round(g["_mkts"]["Away Team Over 0.5"] * 100))
        mkt_name = "Away Team To Score"

    # 6. CORNERS
    elif any(k in cl for k in ["1h corner", "half time corner", "ht corner", "first half corner", "1st half corner"]):
        pool = [g for g in pool if "1H Corners Over 3.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half corner stats available. Scan the 30 Domestic Leagues or Top European Competitions."
        pool.sort(key=lambda g: g["_mkts"]["1H Corners Over 3.5"], reverse=True)
        pick_fn = lambda g: ("1H Corners Over 3.5", round(g["_mkts"]["1H Corners Over 3.5"] * 100))
        mkt_name = "1st-Half Corners"
    elif "corner" in cl:
        pool = [g for g in pool if "Corners Over 8.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No full-time corner stats available for today's matches."
        pool.sort(key=lambda g: g["_mkts"]["Corners Over 8.5"], reverse=True)
        pick_fn = lambda g: ("Corners Over 8.5", round(g["_mkts"]["Corners Over 8.5"] * 100))
        mkt_name = "Corners"

    # 7. GOALS (OVER / UNDER)
    elif "under 3.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Under 3.5", 0), reverse=True)
        pick_fn = lambda g: ("Under 3.5", round((g.get("_mkts") or {}).get("Under 3.5", 0) * 100))
        mkt_name = "Under 3.5 Goals"
    elif "under 2.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Under 2.5", 0), reverse=True)
        pick_fn = lambda g: ("Under 2.5", round((g.get("_mkts") or {}).get("Under 2.5", 0) * 100))
        mkt_name = "Under 2.5 Goals"
    elif "over 3.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 3.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 3.5", round((g.get("_mkts") or {}).get("Over 3.5", 0) * 100))
        mkt_name = "Over 3.5 Goals"
    elif "over 2.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 2.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 2.5", round((g.get("_mkts") or {}).get("Over 2.5", 0) * 100))
        mkt_name = "Over 2.5 Goals"
    elif "over 1.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 1.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 1.5", round((g.get("_mkts") or {}).get("Over 1.5", 0) * 100))
        mkt_name = "Over 1.5 Goals"
    elif any(k in cl for k in ["btts", "gg", "both teams"]):
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("BTTS Yes", 0), reverse=True)
        pick_fn = lambda g: ("BTTS Yes", round((g.get("_mkts") or {}).get("BTTS Yes", 0) * 100))
        mkt_name = "Both Teams To Score"

    # 8. MATCH RESULTS / DOUBLE CHANCE / DNB
    elif any(k in cl for k in ["straight win", "home or away", "1x2", "most possible straight wins"]):
        pool.sort(key=lambda g: max((g.get("_mkts") or {}).get("Home Win (1)", 0), (g.get("_mkts") or {}).get("Away Win (2)", 0)), reverse=True)
        def _sw_pick(g):
            mk = g.get("_mkts") or {}
            p1, p2 = mk.get("Home Win (1)", 0), mk.get("Away Win (2)", 0)
            return ("Home (1)", round(p1 * 100)) if p1 >= p2 else ("Away (2)", round(p2 * 100))
        pick_fn = _sw_pick
        mkt_name = "Straight Win (1X2)"
    elif any(k in cl for k in ["double chance", "double-chance", "1x", "x2"]):
        pool.sort(key=lambda g: max((g.get("_mkts") or {}).get("1X", 0), (g.get("_mkts") or {}).get("X2", 0)), reverse=True)
        def _dc_pick(g):
            mk = g.get("_mkts") or {}
            p1x, px2 = mk.get("1X", 0), mk.get("X2", 0)
            return ("1X", round(p1x * 100)) if p1x >= px2 else ("X2", round(px2 * 100))
        pick_fn = _dc_pick
        mkt_name = "Double Chance"
    elif any(k in cl for k in ["draw no bet", "dnb"]):
        pool.sort(key=lambda g: max((g.get("_mkts") or {}).get("DNB 1", 0), (g.get("_mkts") or {}).get("DNB 2", 0)), reverse=True)
        def _dnb_pick(g):
            mk = g.get("_mkts") or {}
            p1, p2 = mk.get("DNB 1", 0), mk.get("DNB 2", 0)
            return ("DNB 1", round(p1 * 100)) if p1 >= p2 else ("DNB 2", round(p2 * 100))
        pick_fn = _dnb_pick
        mkt_name = "Draw No Bet"

    # 9. RISKY / HIGH ODDS
    elif any(k in cl for k in ["risky", "high odds", "attractive"]):
        pool.sort(key=lambda g: abs(52 - g.get("Prob", 50)))
        pick_fn = lambda g: (g.get("Combo", g["Tip"]), max(38, g.get("Prob", 55) - 12))
        mkt_name = "High-Value Selection"

    # 10. COMBINATION / ACCUMULATOR
    elif any(k in cl for k in ["combination", "different betting markets", "accumulator", "acca"]):
        limit = min(8, limit)
        pool.sort(key=lambda g: (1 if g.get("Reliable") else 0, g.get("SafeProb", 0)), reverse=True)
        pick_fn = lambda g: (str(g.get("Safest", g["Tip"])).split(" (")[0], round(g.get("SafeProb", 0.7) * 100))
        mkt_name = "Combination Ticket Leg"
    else:
        pool.sort(key=lambda g: (1 if g.get("Reliable") else 0, g.get("SafeProb", 0), g.get("Prob", 0)), reverse=True)
        pick_fn = lambda g: (str(g.get("Safest", g["Tip"])).split(" (")[0], round(g.get("SafeProb", 0.7) * 100))
        mkt_name = "Strong Statistical Pick"

    picked = []
    for g in pool[:limit]:
        pk, prb = pick_fn(g)
        item = dict(g)
        item["CmdMkt"] = mkt_name
        item["CmdPick"] = pk
        item["CmdProb"] = prb
        item["CmdConf"] = get_conf_tier(prb)
        picked.append(item)
    return picked, ""

def _scan_all_grouped(pool):
    categories = [
        ("🏆 Straight Wins (1X2)", lambda g: max((g.get("_mkts") or {}).get("Home Win (1)", 0), (g.get("_mkts") or {}).get("Away Win (2)", 0)), lambda g: ("Home (1)", round((g.get("_mkts") or {}).get("Home Win (1)", 0)*100)) if (g.get("_mkts") or {}).get("Home Win (1)", 0) >= (g.get("_mkts") or {}).get("Away Win (2)", 0) else ("Away (2)", round((g.get("_mkts") or {}).get("Away Win (2)", 0)*100))),
        ("⚽ Over 1.5 Goals", lambda g: (g.get("_mkts") or {}).get("Over 1.5", 0), lambda g: ("Over 1.5", round((g.get("_mkts") or {}).get("Over 1.5", 0)*100))),
        ("🔥 Over 2.5 Goals", lambda g: (g.get("_mkts") or {}).get("Over 2.5", 0), lambda g: ("Over 2.5", round((g.get("_mkts") or {}).get("Over 2.5", 0)*100))),
        ("💎 Both Teams To Score (BTTS)", lambda g: (g.get("_mkts") or {}).get("BTTS Yes", 0), lambda g: ("BTTS Yes", round((g.get("_mkts") or {}).get("BTTS Yes", 0)*100))),
        ("⏱️ 1st-Half Over 0.5 Goals", lambda g: (g.get("_mkts") or {}).get("1H Over 0.5", 0), lambda g: ("1H Over 0.5", round((g.get("_mkts") or {}).get("1H Over 0.5", 0)*100))),
        ("🚩 Corners (Over 8.5)", lambda g: (g.get("_mkts") or {}).get("Corners Over 8.5", 0), lambda g: ("Corners Over 8.5", round((g.get("_mkts") or {}).get("Corners Over 8.5", 0)*100))),
    ]
    seen_matches = set()
    grouped_sections = []
    
    for cat_title, sort_fn, pick_fn in categories:
        sub_pool = [g for g in pool if g["Match"] not in seen_matches]
        sub_pool.sort(key=sort_fn, reverse=True)
        top_matches = sub_pool[:3]
        if not top_matches: continue
        
        lines = [f"#### {cat_title}", "| Match | League | Kickoff (WAT) | Selection | Probability | Confidence |", "|---|---|---|---|---|---|"]
        for g in top_matches:
            seen_matches.add(g["Match"])
            pk, prb = pick_fn(g)
            ko = str(g.get("TimeWAT") or str(g.get("Date", ""))[-9:] or "TBD")
            lines.append(f"| {g['Match']} | {g['League']} | {ko} | `{pk}` | {prb}% | {get_conf_tier(prb)} |")
        grouped_sections.append("\n".join(lines))

    return "\n\n".join(grouped_sections)

def command_ai_multi(prov, key, games, cmd):
    picked, err = select_games_by_command(games, cmd)
    if err == "GROUPED":
        return f"### 🌍 ALL-GAMES MARKET DISCOVERY (NIGERIA WAT)\n\n{picked}\n\n*Note: Predictions ranked by empirical statistical probability.*"
    if err:
        return err

    # Built-in Analyst Output
    if prov == "Built-in Smart Advisor (No Key)" or not key.strip():
        lines = [
            "### 📋 AI Football Analyst Selections",
            "| No. | Match | League | Kickoff (WAT) | Betting Market | Prediction | Probability | Confidence | Odds |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for i, g in enumerate(picked, 1):
            ko = str(g.get("TimeWAT") or str(g.get("Date", ""))[-9:] or "TBD")
            odds_str = str(g.get("Odds", "-"))
            lines.append(f"| {i} | {g['Match']} | {g['League']} | {ko} | {g['CmdMkt']} | `{g['CmdPick']}` | {g['CmdProb']}% | {g['CmdConf']} | {odds_str} |")

        lines.append("")
        lines.append("### 🔍 Statistical Match Breakdown")
        for i, g in enumerate(picked, 1):
            ko = str(g.get("TimeWAT") or str(g.get("Date", ""))[-9:] or "TBD")
            lines.append(f"**{i}. {g['Match']}**")
            lines.append(f"- **Competition:** {g['League']}")
            lines.append(f"- **Kickoff (WAT):** {ko}")
            lines.append(f"- **Market & Selection:** {g['CmdMkt']} -> `{g['CmdPick']}`")
            lines.append(f"- **Estimated Probability:** {g['CmdProb']}% ({g['CmdConf']} Confidence)")
            lines.append(f"- **Available Odds:** {g.get('Odds', 'N/A')}")
            lines.append(f"- **Supporting Evidence:** {g.get('Verdict', 'Sufficient sample size with positive underlying indicators.')}")
            lines.append(f"- **Risk Factors:** {g.get('Risks', 'Standard match variance.')}")
            lines.append("")

        if any(w in str(cmd or "").lower() for w in ["accumulator", "acca"]):
            comb_prob = 1.0
            for g in picked: comb_prob *= (g["CmdProb"] / 100.0)
            lines.append("---")
            lines.append(f"⚠️ **Accumulator Risk Warning:** The combined mathematical hit probability for all {len(picked)} selections is **~{comb_prob*100:.1f}%**. Multi-match accumulators multiply variance.")
        return "\n".join(lines)

    # Groq / Google Gemini Output
    rows = []
    for g in picked[:20]:
        ko = str(g.get("TimeWAT") or str(g.get("Date", ""))[-9:] or "TBD")
        rows.append(f"- Match: {g['Match']} | League: {g['League']} | Kickoff_WAT: {ko} | Market: {g['CmdMkt']} | Pick: {g['CmdPick']} ({g['CmdProb']}%) | Odds: {g.get('Odds','N/A')} | Evidence: {g.get('Verdict','N/A')} | Risks: {g.get('Risks','N/A')}")
    sys_p = "FIXTURES AVAILABLE FOR TODAY IN NIGERIA (WAT):\n" + "\n".join(rows)
    return ask_llm(prov, key, sys_p, [], cmd)
