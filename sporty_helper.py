import html
import re

NAVY_PRO_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [data-testid="stAppViewContainer"], section.main {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    background: #0B1120;
    color: #F8FAFC;
    overflow-y: auto !important;
}
.block-container { max-width: 1120px; padding-top: 0.75rem; padding-bottom: 10rem !important; overflow-x: hidden; }
[data-testid="stHeader"] { background: rgba(11,17,32,0.88); backdrop-filter: blur(10px); border-bottom: 1px solid rgba(148,163,184,0.12); }
[data-testid="stSidebar"] { background: #0F172A; border-right: 1px solid rgba(148,163,184,0.14); }
.top-bar { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; background:#0F172A; border:1px solid rgba(148,163,184,0.16); border-radius:12px; padding:10px 14px; margin-bottom:10px; }
.brand-t { font-size:1.08rem; font-weight:800; color:#F8FAFC; letter-spacing:-0.01em; margin:0; }
.brand-s { font-size:0.74rem; color:#94A3B8; margin-top:1px; }
.status-pill { display:inline-flex; align-items:center; gap:5px; background:rgba(16,185,129,0.12); border:1px solid rgba(16,185,129,0.32); color:#34D399; border-radius:999px; padding:3px 10px; font-size:0.73rem; font-weight:600; }
.status-warn { background:rgba(245,158,11,0.12); border-color:rgba(245,158,11,0.32); color:#FBBF24; }
.mcard { background:#111827; border:1px solid rgba(148,163,184,0.15); border-left:3px solid #10B981; border-radius:11px; padding:11px 13px; margin-bottom:8px; width:100%; box-sizing:border-box; overflow-wrap:break-word; transition:border-color 0.15s ease; }
.mcard:hover { border-color:rgba(16,185,129,0.45); }
.glass-card { background:#111827; border:1px solid rgba(148,163,184,0.16); border-radius:11px; padding:12px 14px; margin-bottom:9px; width:100%; box-sizing:border-box; overflow-wrap:break-word; }
.mmeta { font-size:0.74rem; color:#94A3B8; display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; margin-bottom:6px; }
.team-line { display:flex; align-items:center; gap:8px; font-size:0.94rem; font-weight:700; color:#F8FAFC; margin:3px 0; }
.tlogo { width:20px; height:20px; border-radius:50%; object-fit:contain; background:#1E293B; flex-shrink:0; }
.tmono { width:20px; height:20px; border-radius:50%; background:#1E293B; border:1px solid rgba(16,185,129,0.35); color:#34D399; font-size:0.62rem; font-weight:700; display:inline-flex; align-items:center; justify-content:center; flex-shrink:0; }
.prow { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin-top:7px; }
.p-green { background:rgba(16,185,129,0.15); color:#34D399; border:1px solid rgba(16,185,129,0.35); border-radius:6px; padding:2px 8px; font-size:0.75rem; font-weight:700; }
.p-blue { background:rgba(56,189,248,0.14); color:#38BDF8; border:1px solid rgba(56,189,248,0.32); border-radius:6px; padding:2px 8px; font-size:0.75rem; font-weight:700; }
.p-gold { background:rgba(245,158,11,0.14); color:#FBBF24; border:1px solid rgba(245,158,11,0.32); border-radius:6px; padding:2px 8px; font-size:0.75rem; font-weight:700; }
.p-muted { background:rgba(148,163,184,0.12); color:#CBD5E1; border-radius:6px; padding:2px 8px; font-size:0.74rem; font-weight:600; }
.p-live { background:rgba(239,68,68,0.16); color:#F87171; border:1px solid rgba(239,68,68,0.40); border-radius:6px; padding:2px 7px; font-size:0.71rem; font-weight:700; }
.cbar-w { width:100%; height:4px; background:#1E293B; border-radius:99px; margin-top:7px; overflow:hidden; }
.cbar-f { height:100%; background:#10B981; border-radius:99px; }
.mfoot { font-size:0.78rem; color:#CBD5E1; margin-top:6px; line-height:1.35; }
[data-testid="stMetric"] { background:#111827; border:1px solid rgba(148,163,184,0.15); border-radius:10px; padding:8px 10px; }
.stButton>button { background:#059669; color:#FFF; border:1px solid rgba(16,185,129,0.4); border-radius:8px; font-weight:600; font-size:0.84rem; padding:0.38rem 0.75rem; }
.stButton>button:hover { background:#10B981; color:#022C22; }
span[data-baseweb="tag"] { background-color:rgba(16,185,129,0.15) !important; border:1px solid rgba(16,185,129,0.38) !important; color:#A7F3D0 !important; border-radius:6px !important; }
div[data-testid="stRadio"]>div[role="radiogroup"] { gap:6px; flex-wrap:wrap; }
div[data-testid="stRadio"]>div[role="radiogroup"]>label { background:#111827; border:1px solid rgba(148,163,184,0.18); border-radius:8px; padding:4px 11px; }
div[data-testid="stRadio"]>div[role="radiogroup"]>label:has(input:checked) { background:rgba(16,185,129,0.18); border-color:#10B981; }
</style>"""

SPORTY_MENU = {
    "1": "1X2 -> Home (1)", "X": "1X2 -> Draw (X)", "2": "1X2 -> Away (2)",
    "Home Win (1)": "1X2 -> Home (1)", "Draw (X)": "1X2 -> Draw (X)", "Away Win (2)": "1X2 -> Away (2)",
    "1X": "Double Chance -> Home or Draw (1X)", "X2": "Double Chance -> Draw or Away (X2)", "12": "Double Chance -> Home or Away (12)",
    "DNB 1": "Draw No Bet -> Home", "DNB 2": "Draw No Bet -> Away",
    "Over 0.5": "Over/Under -> Over 0.5", "Over 1.5": "Over/Under -> Over 1.5", "Over 2.5": "Over/Under -> Over 2.5", "Over 3.5": "Over/Under -> Over 3.5",
    "Under 1.5": "Over/Under -> Under 1.5", "Under 2.5": "Over/Under -> Under 2.5", "Under 3.5": "Over/Under -> Under 3.5",
    "GG": "GG/NG -> GG", "NG": "GG/NG -> NG", "BTTS Yes": "GG/NG -> GG", "BTTS No": "GG/NG -> NG",
    "1H Over 0.5": "1st Half -> Over 0.5 Goals", "1H Over 1.5": "1st Half -> Over 1.5 Goals", "2H Over 0.5": "2nd Half -> Over 0.5 Goals",
    "Home Team Over 0.5": "Home Team -> Over 0.5 Goals", "Away Team Over 0.5": "Away Team -> Over 0.5 Goals",
    "1H Corners Over 3.5": "1st Half Corners -> Over 3.5", "1H Corners Over 4.5": "1st Half Corners -> Over 4.5",
    "Corners Over 6.5": "Corners -> Over 6.5", "Corners Over 7.5": "Corners -> Over 7.5", "Corners Over 8.5": "Corners -> Over 8.5",
    "Corners Over 9.5": "Corners -> Over 9.5", "Corners Over 10.5": "Corners -> Over 10.5",
    "Cards Over 3.5": "Bookings -> Over 3.5 Cards", "Cards Over 4.5": "Bookings -> Over 4.5 Cards",
    "1 & Over 1.5": "1X2 & O/U -> Home & Over 1.5", "2 & Over 1.5": "1X2 & O/U -> Away & Over 1.5",
    "1X & Under 3.5": "DC & O/U -> 1X & Under 3.5", "X2 & Under 3.5": "DC & O/U -> X2 & Under 3.5", "Over 2.5 & BTTS": "O/U & GG -> Over 2.5 & GG",
}

def match_state(g):
    if g.get("IsFinished"): return "Completed"
    s = str(g.get("Status", "")).upper()
    if any(k in s for k in ["'", "HT", "LIVE", "1H", "2H", "IN_PLAY", "ET", "PEN"]): return "Live"
    return "Upcoming"

def _crest(name, logo=""):
    clean = html.escape(str(name or ""))
    if logo and str(logo).startswith("http"):
        return '<img class="tlogo" src="' + html.escape(str(logo)) + '" alt=""><span>' + clean + '</span>'
    ltr = "".join(w[0] for w in str(name or "FC").split()[:2]).upper() or "FC"
    return '<span class="tmono">' + html.escape(ltr) + '</span><span>' + clean + '</span>'

def _pct(text, default=65):
    m = re.search(r"(\d+)", str(text))
    return int(m.group(1)) if m else default

def _parse_odds(item):
    if item.get("1") and item.get("X") and item.get("2"):
        try: return float(item["1"]), float(item["X"]), float(item["2"])
        except Exception: pass
    raw = str(item.get("Odds") or item.get("1/X/2") or "")
    if "/" in raw:
        pts = raw.split("/")
        if len(pts) == 3:
            try: return float(pts[0]), float(pts[1]), float(pts[2])
            except Exception: pass
    return None, None, None

def _est_leg_odd(pick, prob_pct, o1, ox, o2):
    if o1 and ox and o2:
        if pick in ("1","Home Win (1)"): return round(max(1.12, o1), 2)
        if pick in ("X","Draw (X)"): return round(max(2.40, ox), 2)
        if pick in ("2","Away Win (2)"): return round(max(1.12, o2), 2)
        if pick == "1X": return round(max(1.08, 0.94/(1/o1+1/ox)), 2)
        if pick == "X2": return round(max(1.08, 0.94/(1/o2+1/ox)), 2)
        if pick == "12": return round(max(1.10, 0.94/(1/o1+1/o2)), 2)
        if pick == "DNB 1": return round(max(1.12, o1*(1-1/ox)), 2)
        if pick == "DNB 2": return round(max(1.12, o2*(1-1/ox)), 2)
    p = max(min(prob_pct/100.0, 0.85), 0.22)
    return round(max(1.12, 0.93/p), 2)

def _pick_for_market(item, market_choice):
    mkts = item.get("_mkts") or {}
    if market_choice == "Match Result (1X2)":
        cands = [(k, mkts[k]) for k in ("Home Win (1)","Away Win (2)","Draw (X)") if k in mkts]
        if cands: bk, bp = max(cands, key=lambda x: x[1]); return bk, round(bp*100)
        return str(item.get("Tip","1")), int(item.get("Prob",60))
    if market_choice == "Double Chance":
        cands = [(k, mkts[k]) for k in ("1X","X2","12") if k in mkts]
        if cands: bk, bp = max(cands, key=lambda x: x[1]); return bk, round(bp*100)
        sr = str(item.get("Safest","1X (72%)")); return sr.split(" (")[0].strip(), _pct(sr, 72)
    if market_choice == "Draw No Bet":
        if "DNB 1" in mkts and "DNB 2" in mkts:
            return ("DNB 1", round(mkts["DNB 1"]*100)) if mkts["DNB 1"]>=mkts["DNB 2"] else ("DNB 2", round(mkts["DNB 2"]*100))
        return None, 0
    k_map = {"Over 0.5 Goals":"Over 0.5","Over 1.5 Goals":"Over 1.5","Over 2.5 Goals":"Over 2.5","Over 3.5 Goals":"Over 3.5","Under 1.5 Goals":"Under 1.5","Under 2.5 Goals":"Under 2.5","Under 3.5 Goals":"Under 3.5","BTTS (GG)":"BTTS Yes","1H Over 0.5":"1H Over 0.5","1H Over 1.5":"1H Over 1.5","2H Over 0.5":"2H Over 0.5","Home Team Over 0.5":"Home Team Over 0.5","Away Team Over 0.5":"Away Team Over 0.5","1H Corners Over 3.5":"1H Corners Over 3.5","1H Corners Over 4.5":"1H Corners Over 4.5","Corners Over 8.5":"Corners Over 8.5","Cards Over 3.5":"Cards Over 3.5"}
    if market_choice in k_map:
        k = k_map[market_choice]
        return (k, round(mkts[k]*100)) if k in mkts else (None, 0)
    if mkts:
        cands = [(k, mkts[k]) for k in ["1H Over 0.5","1H Corners Over 3.5","1X","X2","Over 1.5","Under 3.5","DNB 1","DNB 2","Corners Over 8.5","Home Win (1)","Away Win (2)","BTTS Yes","Over 2.5"] if k in mkts]
        if cands: bk, bp = max(cands, key=lambda x: x[1]); return bk, round(bp*100)
    sr = str(item.get("Safest","1X (72%)")); return sr.split(" (")[0].strip(), _pct(sr, 70)

def generate_advanced_ticket(items, market_choice="Best Mixed", num_games=5, min_odd=1.10, max_odd=4.00, risk_level="Low (75%+)", stake=1000.0):
    cands = []
    for item in items:
        if item.get("Data") == "NoData" or item.get("Tip") == "Insufficient Data": continue
        pick, prob = _pick_for_market(item, market_choice)
        if not pick or prob <= 0: continue
        if risk_level.startswith("Low") and prob < 75: continue
        elif risk_level.startswith("Medium") and prob < 60: continue
        elif risk_level.startswith("High") and not (45 <= prob <= 68): continue
        elif risk_level.startswith("Very High") and prob >= 60: continue
        o1, ox, o2 = _parse_odds(item); odd = _est_leg_odd(pick, prob, o1, ox, o2)
        if odd < min_odd or odd > max_odd: continue
        cands.append((prob, item, pick, odd))
    cands.sort(key=lambda x: x[3] if risk_level.startswith("Very High") else x[0], reverse=True)
    legs, total_odds, comb_prob = [], 1.0, 1.0
    for prob, item, pick, odd in cands[:int(num_games)]:
        lg = item.get("League") or item.get("Competition") or "Football"
        total_odds *= odd; comb_prob *= (prob/100.0)
        legs.append({"League":lg,"Date":str(item.get("Date","")),"Match":item["Match"],"Pick":pick,"SportyBet Menu":SPORTY_MENU.get(pick,pick),"Prob":str(prob)+"%","ProbNum":prob,"Est. Odd":odd,"Reason":str(item.get("Verdict") or ("Sample: "+str(item.get("Sample","-")))),"Risk":str(item.get("Risks") or "Standard variance")})
    if not legs: return [], 1.0, 0.0, 0.0, "", "No fixtures matched your filters. Adjust Risk Level, Odds, or Market."
    total_odds, est_payout, comb_pct = round(total_odds, 2), round(stake*total_odds, 2), round(comb_prob*100, 1)
    lines = ["TICKET ("+str(len(legs))+" Legs | "+risk_level+")", "Combined Hit Chance: ~"+str(comb_pct)+"% (Accumulators multiply risk)", "-"*28]
    for i, l in enumerate(legs, 1):
        lines.append(str(i)+". "+l["Match"]+" ("+l["League"]+")")
        lines.append("   "+l["SportyBet Menu"]+" [~"+str(l["Est. Odd"])+" | "+l["Prob"]+"]")
    lines.extend(["-"*28, "Combined Odds: "+str(total_odds)+" | Stake: N"+"{:,.0f}".format(stake)+" -> Return: N"+"{:,.0f}".format(est_payout)])
    return legs, total_odds, est_payout, comb_pct, "\n".join(lines), ""

def render_date_cards(games):
    cards = []
    for g in games:
        lg = html.escape(str(g.get("League","Football")))
        dt = html.escape(str(g.get("DateWAT") or str(g.get("DateTime",""))[:10]))
        tm = html.escape(str(g.get("TimeWAT") or str(g.get("DateTime",""))[11:] or "TBD"))
        ms = match_state(g)
        sb = '<span class="p-live">LIVE '+html.escape(str(g.get("Status","")))+'</span>' if ms=="Live" else ('<span class="p-muted">FT</span>' if ms=="Completed" else '<span class="p-blue">UPCOMING</span>')
        hc, ac = _crest(g.get("Home",""), g.get("LogoH","")), _crest(g.get("Away",""), g.get("LogoA",""))
        oh = ('<span class="p-green">1: '+str(g["1"])+'</span><span class="p-blue">X: '+str(g["X"])+'</span><span class="p-gold">2: '+str(g["2"])+'</span>') if (g.get("1") and g.get("X") and g.get("2")) else '<span class="p-muted">No live odds</span>'
        cards.append('<div class="mcard"><div class="mmeta"><span>'+lg+' · '+dt+' '+tm+'</span>'+sb+'</div><div class="team-line">'+hc+'</div><div class="team-line">'+ac+'</div><div class="prow">'+oh+'</div></div>')
    return "".join(cards)

def render_analysis_cards(rows):
    cards = []
    for r in rows:
        lg = html.escape(str(r.get("League","Football")))
        dt = html.escape((str(r.get("DateWAT") or r.get("Date","")) + " " + str(r.get("TimeWAT",""))).strip())
        odds_t = html.escape(str(r.get("1/X/2") or r.get("Odds") or "-"))
        match_t = str(r.get("Match",""))
        parts = match_t.split(" vs ")
        if len(parts) == 2:
            teams_h = '<div class="team-line">'+_crest(parts[0], r.get("LogoH",""))+'</div><div class="team-line">'+_crest(parts[1], r.get("LogoA",""))+'</div>'
        else:
            teams_h = '<div class="team-line">'+html.escape(match_t)+'</div>'
        mkt_v = html.escape(str(r.get("CmdMkt") or r.get("Market") or "Selection"))
        tip_v = str(r.get("CmdPick") or r.get("Tip","-"))
        prob_v = str(r.get("CmdProb") or r.get("Prob") or "")
        tier_s = str(r.get("Tier") or r.get("CmdConf") or "")
        p_num = int(prob_v) if prob_v.isdigit() else 55
        if "High" in tier_s or p_num >= 75: b_cls, b_lbl = "p-green", "High"
        elif "Medium" in tier_s or p_num >= 60: b_cls, b_lbl = "p-blue", "Medium"
        elif "Insufficient" in tier_s or "Insufficient" in tip_v: b_cls, b_lbl, p_num = "p-muted", "Insufficient Data", 0
        else: b_cls, b_lbl = "p-gold", "Low"
        safe_t, ou_t, bt_t = html.escape(str(r.get("Safest","-"))), html.escape(str(r.get("O/U 2.5","-"))), html.escape(str(r.get("BTTS","-")))
        h1_t, cn_t = html.escape(str(r.get("1H Ov 0.5","-"))), html.escape(str(r.get("Corners","-")))
        extra = (' · 1H: <b>'+h1_t+'</b>' if h1_t!="-" else '') + (' · <b>'+cn_t+'</b>' if cn_t!="-" else '')
        rk = html.escape(str(r.get("Risks","")))
        r_html = ('<div class="mmeta" style="margin-top:4px;color:#FCA5A5;">Risk: '+rk+'</div>') if rk else ''
        cards.append('<div class="mcard"><div class="mmeta"><span>'+lg+' · '+dt+'</span><span>Odds: '+odds_t+'</span></div>'+teams_h+'<div class="prow"><span class="p-green">'+mkt_v+': '+html.escape(tip_v)+((' ('+prob_v+'%)') if prob_v else '')+'</span><span class="'+b_cls+'">'+b_lbl+'</span><span class="p-gold">O/U 2.5: '+ou_t+'</span></div><div class="cbar-w"><div class="cbar-f" style="width:'+str(min(100,p_num))+'%;"></div></div><div class="mfoot">Safe: <b>'+safe_t+'</b> · BTTS: <b>'+bt_t+'</b>'+extra+'</div>'+r_html+'</div>')
    return "".join(cards)

def render_sporty_cards(legs):
    cards = []
    for i, l in enumerate(legs, 1):
        cards.append('<div class="mcard"><div class="mmeta"><span>LEG '+str(i)+' · '+html.escape(str(l["League"]))+'</span><span>Est. Odd: '+str(l["Est. Odd"])+'</span></div><div class="team-line">'+html.escape(str(l["Match"]))+'</div><div class="prow"><span class="p-green">'+html.escape(str(l["SportyBet Menu"]))+'</span><span class="p-blue">Prob: '+html.escape(str(l["Prob"]))+'</span></div><div class="mfoot">'+html.escape(str(l.get("Reason","")))+'</div><div class="mmeta" style="color:#FCA5A5;margin-top:3px;">Risk: '+html.escape(str(l.get("Risk","")))+'</div></div>')
    return "".join(cards)
