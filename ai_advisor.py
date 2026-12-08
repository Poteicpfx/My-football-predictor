import re
import requests

def build_ctx(res, h2h, comp, news=None):
    r = res["_raw"]
    h5, a5, h10, a10 = r["h5"], r["a5"], r["h10"], r["a10"]
    h2h_txt = "None" if h2h.empty else h2h.to_string(index=False)
    lines = [
        "Comp: " + str(comp) + " | Match: " + str(res["Match"]) + " | Odds: " + str(res["1"]) + "/" + str(res["X"]) + "/" + str(res["2"]),
        "Standings: " + str(r["home"]) + " [" + str(r["h_pos"]) + "] vs " + str(r["away"]) + " [" + str(r["a_pos"]) + "] | Sample: " + str(h10["n"]) + "/" + str(a10["n"]) + "G",
        "xG: " + str(r["home"]) + " " + "{:.2f}".format(r["eh"]) + " - " + "{:.2f}".format(r["ea"]) + " " + str(r["away"]),
        "Tip: " + str(res["Tip"]) + " (" + str(res["Prob"]) + "%, " + str(res["Tier"]) + ")",
        "1X2: 1=" + "{:.1f}".format(r["p1"]*100) + "% X=" + "{:.1f}".format(r["px"]*100) + "% 2=" + "{:.1f}".format(r["p2"]*100) + "% | DNB1=" + "{:.1f}".format(r["dnb1"]*100) + "% DNB2=" + "{:.1f}".format(r["dnb2"]*100) + "%",
        "Goals: O1.5=" + "{:.1f}".format(r["po15"]*100) + "% O2.5=" + "{:.1f}".format(r["po25"]*100) + "% BTTS=" + "{:.1f}".format(r["pbtts"]*100) + "% | 1H Ov0.5=" + str(res["1H Ov 0.5"]) + " | Corners=" + str(res["Corners"]),
        "Home L5: " + str(h5["form"]) + " Pwr=" + str(h5["power"]) + " | Away L5: " + str(a5["form"]) + " Pwr=" + str(a5["power"]),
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
        "Standings: " + str(r["home"]) + " [" + str(r["h_pos"]) + "] vs " + str(r["away"]) + " [" + str(r["a_pos"]) + "] | Sample: " + str(r["h10"]["n"]) + "/" + str(r["a10"]["n"]) + "G",
        "",
        "1. **" + str(mkts[0][0]) + "** - " + "{:.1f}".format(mkts[0][1]*100) + "%",
        "2. **" + str(mkts[1][0]) + "** - " + "{:.1f}".format(mkts[1][1]*100) + "%",
        "3. **" + str(mkts[2][0]) + "** - " + "{:.1f}".format(mkts[2][1]*100) + "%",
        "",
        "**1H Ov 0.5:** " + str(res["1H Ov 0.5"]) + " | **Corners:** " + str(res["Corners"]),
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

    if "corner" in cl:
        pool = [g for g in pool if "Corners Over 8.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No corner stats available for today's scanned matches. Use the 30 Domestic Leagues or Top European Leagues."
        pool.sort(key=lambda g: g["_mkts"]["Corners Over 8.5"], reverse=True)
        pick_fn = lambda g: ("Corners Over 8.5", round(g["_mkts"]["Corners Over 8.5"] * 100))
    elif "1h" in cl or "first half" in cl:
        pool = [g for g in pool if "1H Over 0.5" in (g.get("_mkts") or {})]
        if not pool: return [], "No 1st-half goal stats available for these matches."
        pool.sort(key=lambda g: g["_mkts"]["1H Over 0.5"], reverse=True)
        pick_fn = lambda g: ("1H Over 0.5", round(g["_mkts"]["1H Over 0.5"] * 100))
    elif "over 2.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 2.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 2.5", round((g.get("_mkts") or {}).get("Over 2.5", 0) * 100))
    elif "over 1.5" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("Over 1.5", 0), reverse=True)
        pick_fn = lambda g: ("Over 1.5", round((g.get("_mkts") or {}).get("Over 1.5", 0) * 100))
    elif "btts" in cl or "gg" in cl or "both teams" in cl:
        pool.sort(key=lambda g: (g.get("_mkts") or {}).get("BTTS Yes", 0), reverse=True)
        pick_fn = lambda g: ("BTTS Yes", round((g.get("_mkts") or {}).get("BTTS Yes", 0) * 100))
    elif "straight win" in cl or "home or away" in cl or "1x2" in cl:
        pool.sort(key=lambda g: max((g.get("_mkts") or {}).get("Home Win (1)", 0), (g.get("_mkts") or {}).get("Away Win (2)", 0)), reverse=True)
        def _sw(g):
            mk = g.get("_mkts") or {}
            p1, p2 = mk.get("Home Win (1)", 0), mk.get("Away Win (2)", 0)
            return ("1", round(p1 * 100)) if p1 >= p2 else ("2", round(p2 * 100))
        pick_fn = _sw
    elif "risky" in cl or "high odds" in cl or "attractive" in cl:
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
        lines.append("*Note: Probabilities are calibrated estimates, not guarantees. Accumulators multiply combined risk.*")
        return "\n".join(lines)

    rows = []
    for g in picked[:20]:
        rows.append("- " + str(g["Date"]) + " | " + str(g["League"]) + " | " + str(g["Match"]) + " | Odds=" + str(g["Odds"]) + " | Pick=" + str(g["CmdPick"]) + " (" + str(g["CmdProb"]) + "%) | Sample=" + str(g.get("Sample", "-")) + " | Risks=" + str(g.get("Risks", "-")))
    sys_p = "You are a disciplined football betting analyst. Review these filtered statistical selections:\n" + "\n".join(rows) + "\n\nRespond to the user command using ONLY these matches and numbers. Never describe accumulators as guaranteed or risk-free. Include brief reasons and key risks."
    return ask_llm(prov, key, sys_p, [], cmd)
