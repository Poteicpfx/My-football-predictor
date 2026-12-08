import re
import requests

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
        "**Risks:** " + str(res["Risks"]),
    ])

def ask_llm(prov, key, sys_p, hist, q):
    k = key.strip()
    if prov == "Groq (Free AI)":
        msgs = [{"role": "system", "content": sys_p}]
        for m in hist[-6:]:
            msgs.append({"role": m.get("role", "user"), "content": str(m.get("content", ""))})
        msgs.append({"role": "user", "content": str(q)})
        err = ""
        for m in ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]:
            try:
                r = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"},
                    json={"model": m, "messages": msgs, "temperature": 0.3}, timeout=25,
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
                "https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent?key=" + k,
                headers={"Content-Type": "application/json"},
                json={"system_instruction": {"parts": [{"text": sys_p}]}, "contents": contents, "generationConfig": {"temperature": 0.3}},
                timeout=25,
            )
            if r.status_code == 200: return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            err = "Gemini Error " + str(r.status_code) + ": " + str(r.text[:150])
        except Exception as e: err = str(e)
    return err

def select_games_by_command(games, cmd):
    cl = str(cmd or "").lower()
    m_num = re.search(r"\b(\d+)\b", cl)
    limit = min(20, max(1, int(m_num.group(1)))) if m_num else 10
    pool = [g for g in games if g.get("Reliable")] or [g for g in games if g.get("Data") != "NoData"]
    if not pool:
        return [], "No matches with reliable statistics found. Try another date or league."

    for kw in ["champions league", "europa", "conference", "premier league", "la liga", "bundesliga", "serie a", "ligue 1"]:
        if kw in cl:
            sub = [g for g in pool if kw in str(g.get("League", "")).lower()]
            if sub: pool = sub; break

    is_1h_corner = any(k in cl for k in ["1h corner", "half time corner", "ht corner", "first half corner", "1st half corner"])
    is_1h_goal = any(k in cl for k in ["1h goal", "1h over", "first half goal", "half time goal", "ht goal", "1st half goal", "1h 0.5"])

    if is_1h_corner:
        pool = [g for g in pool if "1H Corners Over 3.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half corner stats available. Scan the 30 Domestic Leagues or Top European Competitions."
        pool.sort(key=lambda g: g["_mkts"]["1H Corners Over 3.5"], reverse=True)
        pick_fn = lambda g: ("1H Corners Over 3.5", round(g["_mkts"]["1H Corners Over 3.5"] * 100))
    elif is_1h_goal:
        pool = [g for g in pool if "1H Over 0.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half goal stats available for these matches."
        pool.sort(key=lambda g: g["_mkts"]["1H Over 0.5"], reverse=True)
        pick_fn = lambda g: ("1H Over 0.5", round(g["_mkts"]["1H Over 0.5"] * 100))
    elif "corner" in cl:
        pool = [g for g in pool if "Corners Over 8.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No full-time corner stats available for today's matches."
        pool.sort(key=lambda g: g["_mkts"]["Corners Over 8.5"], reverse=True)
        pick_fn = lambda g: ("Corners Over 8.5", round(g["_mkts"]["Corners Over 8.5"] * 100))
    elif "over 2.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 2.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 2.5", round((g.get("_mkts") or {}).get("Over 2.5", 0) * 100))
    elif "over 1.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 1.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 1.5", round((g.get("_mkts") or {}).get("Over 1.5", 0) * 100))
    elif any(k in cl for k in ["btts", "gg", "both teams"]):
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("BTTS Yes", 0), reverse=True)
        pick_fn = lambda g: ("BTTS Yes", round((g.get("_mkts") or {}).get("BTTS Yes", 0) * 100))
    elif any(k in cl for k in ["straight win", "home or away", "1x2"]):
        def _sw_sort(g):
            mk = g.get("_mkts") or {}
            return max(mk.get("Home Win (1)", 0), mk.get("Away Win (2)", 0))
        pool.sort(key=_sw_sort, reverse=True)
        def _sw_pick(g):
            mk = g.get("_mkts") or {}
            p1, p2 = mk.get("Home Win (1)", 0), mk.get("Away Win (2)", 0)
            return ("1", round(p1 * 100)) if p1 >= p2 else ("2", round(p2 * 100))
        pick_fn = _sw_pick
    elif any(k in cl for k in ["risky", "high odds", "attractive"]):
        pool.sort(key=lambda g: abs(55 - g.get("Prob", 50)))
        pick_fn = lambda g: (g.get("Combo", g["Tip"]), max(38, g.get("Prob", 55) - 12))
    else:
        pool.sort(key=lambda g: (1 if g.get("Reliable") else 0, g.get("SafeProb", 0), g.get("Prob", 0)), reverse=True)
        pick_fn = lambda g: (str(g.get("Safest", g["Tip"])).split(" (")[0], round(g.get("SafeProb", 0.7) * 100))

    picked = []
    for g in pool[:limit]:
        pk, prb = pick_fn(g)
        item = dict(g)
        item["CmdPick"] = pk
        item["CmdProb"] = prb
        picked.append(item)
    return picked, ""

def command_ai_multi(prov, key, games, cmd):
    picked, err = select_games_by_command(games, cmd)
    if err: return err
    if prov == "Built-in Smart Advisor (No Key)" or not key.strip():
        lines = ["**AI Statistical Selection (" + str(len(picked)) + " Matches):**", ""]
        for i, g in enumerate(picked, 1):
            lines.append(str(i) + ". **" + g["Match"] + "** (" + g["League"] + " | " + g["Date"] + ")")
            lines.append("   Selection: `" + g["CmdPick"] + "` (" + str(g["CmdProb"]) + "%) | Sample: " + g.get("Sample", "-") + " | Risk: " + g.get("Risks", "-"))
        lines.append("")
        lines.append("*Note: Probabilities are calibrated estimates, not guarantees.*")
        return "\n".join(lines)

    rows = []
    for g in picked[:20]:
        rows.append("- " + str(g["Date"]) + " | " + str(g["League"]) + " | " + str(g["Match"]) + " | Odds=" + str(g["Odds"]) + " | Pick=" + str(g["CmdPick"]) + " (" + str(g["CmdProb"]) + "%) | Sample=" + str(g.get("Sample", "-")) + " | Risks=" + str(g.get("Risks", "-")))
    sys_p = "You are a disciplined football betting analyst. Review these filtered statistical selections:\n" + "\n".join(rows) + "\n\nRespond to the user command using ONLY these matches and numbers. Never describe accumulators as guaranteed. Cite exact probabilities and key risks concisely."
    return ask_llm(prov, key, sys_p, [], cmd)
