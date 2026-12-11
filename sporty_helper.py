import html
import re

SPORTY_MENU = {
    "1": "1X2 -> Home (1)",
    "X": "1X2 -> Draw (X)",
    "2": "1X2 -> Away (2)",
    "Home Win (1)": "1X2 -> Home (1)",
    "Draw (X)": "1X2 -> Draw (X)",
    "Away Win (2)": "1X2 -> Away (2)",
    "1X": "Double Chance -> Home or Draw (1X)",
    "X2": "Double Chance -> Draw or Away (X2)",
    "12": "Double Chance -> Home or Away (12)",
    "DNB 1": "Draw No Bet -> Home",
    "DNB 2": "Draw No Bet -> Away",
    "Over 0.5": "Over/Under -> Over 0.5",
    "Over 1.5": "Over/Under -> Over 1.5",
    "Over 2.5": "Over/Under -> Over 2.5",
    "Over 3.5": "Over/Under -> Over 3.5",
    "Under 1.5": "Over/Under -> Under 1.5",
    "Under 2.5": "Over/Under -> Under 2.5",
    "Under 3.5": "Over/Under -> Under 3.5",
    "GG": "GG/NG -> GG (Both Teams Score)",
    "NG": "GG/NG -> NG (No GG)",
    "BTTS Yes": "GG/NG -> GG (Both Teams Score)",
    "BTTS No": "GG/NG -> NG (No GG)",
    "1H Over 0.5": "1st Half -> Over 0.5 Goals",
    "1H Over 1.5": "1st Half -> Over 1.5 Goals",
    "2H Over 0.5": "2nd Half -> Over 0.5 Goals",
    "Home Team Over 0.5": "Home Team -> Over 0.5 Goals",
    "Away Team Over 0.5": "Away Team -> Over 0.5 Goals",
    "Home Team Over 1.5": "Home Team -> Over 1.5 Goals",
    "Away Team Over 1.5": "Away Team -> Over 1.5 Goals",
    "HT 1": "Half Time Result -> Home",
    "HT X": "Half Time Result -> Draw",
    "HT 2": "Half Time Result -> Away",
    "Asian Handicap Home -0.5": "Asian Handicap -> Home -0.5",
    "Asian Handicap Away +0.5": "Asian Handicap -> Away +0.5",
    "Asian Handicap Away -0.5": "Asian Handicap -> Away -0.5",
    "Asian Handicap Home +0.5": "Asian Handicap -> Home +0.5",
    "1H Corners Over 3.5": "1st Half Corners -> Over 3.5",
    "1H Corners Over 4.5": "1st Half Corners -> Over 4.5",
    "Corners Over 6.5": "Corners -> Over 6.5",
    "Corners Over 7.5": "Corners -> Over 7.5",
    "Corners Over 8.5": "Corners -> Over 8.5",
    "Corners Over 9.5": "Corners -> Over 9.5",
    "Corners Over 10.5": "Corners -> Over 10.5",
    "Corners Under 8.5": "Corners -> Under 8.5",
    "Corners Under 9.5": "Corners -> Under 9.5",
    "Home Corners Over 3.5": "Home Corners -> Over 3.5",
    "Away Corners Over 3.5": "Away Corners -> Over 3.5",
    "Cards Over 3.5": "Bookings -> Over 3.5 Cards",
    "Cards Over 4.5": "Bookings -> Over 4.5 Cards",
    "1 & Over 1.5": "1X2 & O/U -> Home & Over 1.5",
    "2 & Over 1.5": "1X2 & O/U -> Away & Over 1.5",
    "1X & Under 3.5": "DC & O/U -> 1X & Under 3.5",
    "X2 & Under 3.5": "DC & O/U -> X2 & Under 3.5",
    "Over 2.5 & BTTS": "O/U & GG -> Over 2.5 & GG",
}

def _pct(text, default=65):
    m = re.search(r"(\d+)", str(text))
    return int(m.group(1)) if m else default

def _parse_odds(item):
    if item.get("1") and item.get("X") and item.get("2"):
        try:
            return float(item["1"]), float(item["X"]), float(item["2"])
        except Exception:
            pass
    raw = str(item.get("Odds") or item.get("1/X/2") or "")
    if "/" in raw:
        parts = raw.split("/")
        if len(parts) == 3:
            try:
                return float(parts[0]), float(parts[1]), float(parts[2])
            except Exception:
                pass
    return None, None, None

def _est_leg_odd(pick, prob_pct, o1, ox, o2):
    if o1 and ox and o2:
        if pick in ("1", "Home Win (1)"): return round(max(1.12, o1), 2)
        if pick in ("X", "Draw (X)"): return round(max(2.40, ox), 2)
        if pick in ("2", "Away Win (2)"): return round(max(1.12, o2), 2)
        if pick == "1X": return round(max(1.08, 0.94 / (1/o1 + 1/ox)), 2)
        if pick == "X2": return round(max(1.08, 0.94 / (1/o2 + 1/ox)), 2)
        if pick == "12": return round(max(1.10, 0.94 / (1/o1 + 1/o2)), 2)
        if pick == "DNB 1": return round(max(1.12, o1 * (1 - 1/ox)), 2)
        if pick == "DNB 2": return round(max(1.12, o2 * (1 - 1/ox)), 2)
    p = max(min(prob_pct / 100.0, 0.85), 0.22)
    return round(max(1.12, 0.93 / p), 2)

def _pick_for_market(item, market_choice):
    mkts = item.get("_mkts") or {}
    if market_choice == "Match Result (1X2)":
        cands = [(k, mkts[k]) for k in ("Home Win (1)", "Away Win (2)", "Draw (X)") if k in mkts]
        if cands:
            bk, bp = max(cands, key=lambda x: x[1])
            return bk, round(bp * 100)
        return str(item.get("Tip", "1")), int(item.get("Prob", 60))
    if market_choice == "Double Chance":
        cands = [(k, mkts[k]) for k in ("1X", "X2", "12") if k in mkts]
        if cands:
            bk, bp = max(cands, key=lambda x: x[1])
            return bk, round(bp * 100)
        sr = str(item.get("Safest", "1X (72%)"))
        return sr.split(" (")[0].strip(), _pct(sr, 72)
    if market_choice == "Draw No Bet":
        if "DNB 1" in mkts and "DNB 2" in mkts:
            return ("DNB 1", round(mkts["DNB 1"] * 100)) if mkts["DNB 1"] >= mkts["DNB 2"] else ("DNB 2", round(mkts["DNB 2"] * 100))
        return None, 0
    if market_choice in ("Over 0.5 Goals", "Over 1.5 Goals", "Over 2.5 Goals", "Over 3.5 Goals", "Under 1.5 Goals", "Under 2.5 Goals", "Under 3.5 Goals", "BTTS (GG)", "1H Over 0.5", "1H Over 1.5", "2H Over 0.5", "Home Team Over 0.5", "Away Team Over 0.5", "1H Corners Over 3.5", "Corners Over 8.5", "Cards Over 3.5"):
        k_map = {
            "Over 0.5 Goals": "Over 0.5", "Over 1.5 Goals": "Over 1.5", "Over 2.5 Goals": "Over 2.5", "Over 3.5 Goals": "Over 3.5",
            "Under 1.5 Goals": "Under 1.5", "Under 2.5 Goals": "Under 2.5", "Under 3.5 Goals": "Under 3.5",
            "BTTS (GG)": "BTTS Yes", "1H Over 0.5": "1H Over 0.5", "1H Over 1.5": "1H Over 1.5", "2H Over 0.5": "2H Over 0.5",
            "Home Team Over 0.5": "Home Team Over 0.5", "Away Team Over 0.5": "Away Team Over 0.5",
            "1H Corners Over 3.5": "1H Corners Over 3.5", "Corners Over 8.5": "Corners Over 8.5", "Cards Over 3.5": "Cards Over 3.5"
        }
        k = k_map.get(market_choice)
        if k and k in mkts:
            return k, round(mkts[k] * 100)
        return None, 0
    if mkts:
        safe_keys = ["1H Over 0.5", "1H Corners Over 3.5", "1X", "X2", "Over 1.5", "Under 3.5", "Home Team Over 0.5", "Away Team Over 0.5", "DNB 1", "DNB 2", "Corners Over 8.5", "Home Win (1)", "Away Win (2)", "BTTS Yes", "Over 2.5"]
        cands = [(k, mkts[k]) for k in safe_keys if k in mkts]
        if cands:
            bk, bp = max(cands, key=lambda x: x[1])
            return bk, round(bp * 100)
    sr = str(item.get("Safest", "1X (72%)"))
    return sr.split(" (")[0].strip(), _pct(sr, 70)

def generate_advanced_ticket(items, market_choice="Best Mixed", num_games=5, min_odd=1.10, max_odd=4.00, risk_level="Low (75%+)", stake=1000.0):
    cands = []
    for item in items:
        if item.get("Data") == "NoData" or item.get("Tip") == "Insufficient Data":
            continue
        pick, prob = _pick_for_market(item, market_choice)
        if not pick or prob <= 0:
            continue
        if risk_level.startswith("Low") and prob < 75: continue
        elif risk_level.startswith("Medium") and prob < 60: continue
        elif risk_level.startswith("High") and not (45 <= prob <= 68): continue
        elif risk_level.startswith("Very High") and prob >= 60: continue
        o1, ox, o2 = _parse_odds(item)
        odd = _est_leg_odd(pick, prob, o1, ox, o2)
        if odd < min_odd or odd > max_odd:
            continue
        cands.append((prob, item, pick, odd))

    if risk_level.startswith("Very High"):
        cands.sort(key=lambda x: x[3], reverse=True)
    else:
        cands.sort(key=lambda x: x[0], reverse=True)

    legs, total_odds, comb_prob = [], 1.0, 1.0
    for prob, item, pick, odd in cands[:int(num_games)]:
        lg = item.get("League") or item.get("Competition") or "Football"
        menu = SPORTY_MENU.get(pick, pick)
        total_odds *= odd
        comb_prob *= (prob / 100.0)
        legs.append({
            "League": lg, "Date": str(item.get("Date", "")), "Match": item["Match"],
            "Pick": pick, "SportyBet Menu": menu, "Prob": str(prob) + "%",
            "ProbNum": prob, "Est. Odd": odd,
            "Reason": str(item.get("Verdict") or ("Sample: " + str(item.get("Sample", "-")))),
            "Risk": str(item.get("Risks") or "Standard variance"),
        })

    if not legs:
        return [], 1.0, 0.0, 0.0, "", "No matches matched your filters (adjust Risk Level, Min/Max Odds, or Market)."

    total_odds = round(total_odds, 2)
    est_payout = round(stake * total_odds, 2)
    comb_pct = round(comb_prob * 100, 1)
    lines = [
        "AI TICKET (" + str(len(legs)) + " Legs | " + risk_level + ")",
        "Combined Hit Chance: ~" + str(comb_pct) + "% (Accumulators multiply risk)",
        "----------------------------",
    ]
    for i, l in enumerate(legs, 1):
        lines.append(str(i) + ". " + l["Match"] + " (" + l["League"] + ")")
        lines.append("   >> " + l["SportyBet Menu"] + " [~" + str(l["Est. Odd"]) + " | " + l["Prob"] + "]")
    lines.append("----------------------------")
    lines.append("Combined Odds: " + str(total_odds) + " | Stake: N" + "{:,.0f}".format(stake) + " -> Return: N" + "{:,.0f}".format(est_payout))
    return legs, total_odds, est_payout, comb_pct, "\n".join(lines), ""

def build_sporty_ticket(items, style="Safest Acca", max_legs=5, stake=1000.0):
    m = "Double Chance" if "Safest" in style else ("Match Result (1X2)" if "Best Tip" in style else ("Over 2.5 Goals" if "Goals" in style else "Best Mixed"))
    r = "Medium (60%+)" if "Safest" in style else "High (45-68%)"
    legs, toto, estp, _, txt, _ = generate_advanced_ticket(items, m, max_legs, 1.05, 8.0, r, stake)
    if not legs:
        legs, toto, estp, _, txt, _ = generate_advanced_ticket(items, "Best Mixed", max_legs, 1.05, 10.0, "High (45-68%)", stake)
    return legs, toto, estp, txt

def render_date_cards(games):
    cards = []
    for g in games:
        lg = html.escape(str(g.get("League", "Soccer")))
        tm = html.escape(str(g.get("TimeWAT") or str(g.get("DateTime", ""))[-9:] or "TBD"))
        hm, aw = html.escape(str(g.get("Home", ""))), html.escape(str(g.get("Away", "")))
        oh = ('<span class="p-green">1: '+str(g["1"])+'</span><span class="p-blue">X: '+str(g["X"])+'</span><span class="p-gold">2: '+str(g["2"])+'</span>') if (g.get("1") and g.get("X") and g.get("2")) else '<span class="p-muted">No live odds</span>'
        cards.append('<div class="mcard"><div class="mmeta">'+lg+' - '+tm+'</div><div class="mtitle">'+hm+' vs '+aw+'</div><div class="prow">'+oh+'</div></div>')
    return "".join(cards)

def render_analysis_cards(rows):
    cards = []
    for r in rows:
        dt = html.escape(str(r.get("DateWAT") or r.get("Date", "")))
        tm = html.escape(str(r.get("TimeWAT") or "") or "")
        dt_full = (dt + " " + tm).strip()
        lg = (html.escape(str(r["League"])) + " - ") if r.get("League") else ""
        odds_t = html.escape(str(r.get("1/X/2") or r.get("Odds") or "-"))
        match_t = html.escape(str(r.get("Match", "")))
        tip_v = str(r.get("CmdPick") or r.get("Tip", "-"))
        prob_v = str(r.get("CmdProb") or r.get("Prob") or "")
        tip_t = html.escape(tip_v + (" (" + prob_v + "%)" if prob_v else ""))
        safe_t = html.escape(str(r.get("Safest", "-")))
        h1_t = html.escape(str(r.get("1H Ov 0.5", "-")))
        cn_t = html.escape(str(r.get("Corners", "-")))
        ou_t = html.escape(str(r.get("O/U 2.5", "-")))
        bt_t = html.escape(str(r.get("BTTS", "-")))
        rk_t = html.escape(str(r.get("Risks", "")))
        
        # Confidence visual badges
        tier_str = str(r.get("Tier") or r.get("CmdConf") or "")
        if "High" in tier_str or "Strong" in tier_str:
            badge_html = '<span class="p-green">High Confidence</span>'
        elif "Medium" in tier_str or "Moderate" in tier_str:
            badge_html = '<span class="p-blue">Medium Confidence</span>'
        elif "Insufficient" in tier_str or tip_v == "Insufficient Data":
            badge_html = '<span class="p-muted" style="color:#f87171;">Insufficient Data</span>'
        else:
            badge_html = '<span class="p-gold">Low Confidence</span>'

        extra = (' | 1H: <b>'+h1_t+'</b>' if h1_t != "-" else '') + (' | <b>'+cn_t+'</b>' if cn_t != "-" else '')
        rfoot = ('<div class="mmeta" style="margin-top:4px;color:#fca5a5;">Risk: '+rk_t+'</div>' if rk_t else '')
        cards.append('<div class="mcard"><div class="mmeta">'+lg+dt_full+' | Odds: '+odds_t+'</div><div class="mtitle">'+match_t+'</div><div class="prow"><span class="p-green">Pick: '+tip_t+'</span>'+badge_html+'<span class="p-gold">O/U 2.5: '+ou_t+'</span></div><div class="mfoot">Safe: <b>'+safe_t+'</b> | BTTS: <b>'+bt_t+'</b>'+extra+'</div>'+rfoot+'</div>')
    return "".join(cards)

def render_sporty_cards(legs):
    cards = []
    for i, l in enumerate(legs, 1):
        rsn = html.escape(str(l.get("Reason", "")))
        rsk = html.escape(str(l.get("Risk", "")))
        cards.append('<div class="mcard"><div class="mmeta">LEG #'+str(i)+' - '+html.escape(str(l["League"]))+'</div><div class="mtitle">'+html.escape(str(l["Match"]))+'</div><div class="prow"><span class="p-green">>> '+html.escape(str(l["SportyBet Menu"]))+'</span><span class="p-blue">Prob: '+html.escape(str(l["Prob"]))+'</span><span class="p-gold">~'+str(l["Est. Odd"])+'</span></div><div class="mfoot">'+rsn+'</div><div class="mmeta" style="color:#fca5a5;margin-top:3px;">Risk: '+rsk+'</div></div>')
    return "".join(cards)
