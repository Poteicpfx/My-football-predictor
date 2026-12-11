from market_engine import *
from ai_advisor import *

def _pack_scan(lg, dt, a, has_o, o1, ox, o2, dtag, lh="", la="", dw="", tw=""):
    r = a["_raw"]
    return {
        "League": lg, "Date": dt, "Match": a["Match"],
        "DateWAT": dw or str(dt)[:10], "TimeWAT": tw or str(dt)[11:16],
        "Odds": (str(o1) + "/" + str(ox) + "/" + str(o2)) if has_o else "-",
        "1": o1 if has_o else None, "X": ox if has_o else None, "2": o2 if has_o else None,
        "Market": a["Market"], "Tip": a["Tip"], "Prob": a["Prob"], "Tier": a["Tier"],
        "Conf": a["Conf"], "Safest": a["Safest"], "SafeProb": r["sprob"], "Combo": a["Combo"],
        "O/U 2.5": a["O/U 2.5"], "BTTS": a["BTTS"], "1H Ov 0.5": a["1H Ov 0.5"],
        "Corners": a["Corners"], "Score": a["Score"], "Risks": a["Risks"],
        "MaxEV": r["bev"] if has_o else 0.0, "BestEVSide": r["bevs"] if has_o else "-",
        "Data": dtag, "LogoH": lh, "LogoA": la, "Verdict": r["verdict"],
        "Reliable": r["reliable"], "Sample": str(r["h10"]["n"]) + "/" + str(r["a10"]["n"]),
        "_mkts": r["mkts"],
    }

def _match_builtin_df(lg_str):
    s = str(lg_str or "").lower()
    if "2" in s or "women" in s or "femenina" in s: return pd.DataFrame()
    for kw, code in [("english-premier","E0"),("premier league","E0"),("championship","E1"),("laliga","SP1"),("la liga","SP1"),("bundesliga","D1"),("serie a","I1"),("ligue 1","F1"),("eredivisie","N1"),("primeira","P1"),("liga portugal","P1")]:
        if kw in s: return load_main_csv(code)[0]
    if "champions league" in s: return load_espn("uefa.champions")[0]
    if "europa league" in s: return load_espn("uefa.europa")[0]
    return pd.DataFrame()

def enrich_date_games(games, gkey, odds_dict, max_leagues=25):
    ldfs = {}
    if gkey:
        lids, seen = [], set()
        for g in games:
            lid = g.get("LeagueId")
            if lid and lid not in seen: seen.add(lid); lids.append(lid)
        for lid in lids[:max_leagues]: ldfs[lid] = load_goal_results_fast(lid, gkey)
    bc, rows = {}, []
    for g in games:
        lid, lgn = g.get("LeagueId"), str(g.get("League", "Soccer"))
        if lgn not in bc: bc[lgn] = _match_builtin_df(lgn)
        df_h = bc[lgn] if not bc[lgn].empty else (ldfs.get(lid, pd.DataFrame()) if lid else pd.DataFrame())
        fo = find_odds(g["Home"], g["Away"], odds_dict)
        if g.get("1") and g.get("X") and g.get("2"): has_o, o1, ox, o2 = True, float(g["1"]), float(g["X"]), float(g["2"])
        elif fo: has_o, o1, ox, o2 = True, fo[0], fo[1], fo[2]
        else: has_o, o1, ox, o2 = False, 1.85, 3.50, 4.20
        a = analyze_fixture(df_h, g["Home"], g["Away"], o1, ox, o2); r = a["_raw"]
        has_h = r["reliable"]
        tag = "Stats" if has_h else ("Odds Only" if has_o else "No Data")
        rows.append({
            "League": lgn + " [" + tag + "]", "Date": g.get("DateTime", ""),
            "DateWAT": g.get("DateWAT", ""), "TimeWAT": g.get("TimeWAT", ""),
            "Match": a["Match"],
            "1/X/2": (str(o1) + "/" + str(ox) + "/" + str(o2)) if has_o else "-",
            "Tip": a["Tip"], "Conf": a["Conf"], "Prob": a["Prob"], "Tier": a["Tier"],
            "Safest": a["Safest"], "Combo": a["Combo"], "O/U 2.5": a["O/U 2.5"],
            "BTTS": a["BTTS"], "1H Ov 0.5": a["1H Ov 0.5"], "Corners": a["Corners"], "Score": a["Score"],
            "_mkts": r["mkts"], "Risks": a["Risks"], "Data": tag,
        })
    return rows

def scan_selected_leagues(league_names, odds_dict):
    res = []
    for lname in league_names:
        slug = SCAN_LEAGUES.get(lname)
        if not slug: continue
        df_csv = _match_builtin_df(lname)
        df_e, up, _ = load_espn(slug)
        df_use = df_csv if not df_csv.empty else df_e
        for dt, fh, fa, eo1, eox, eo2, _ in up:
            fo = find_odds(fh, fa, odds_dict); has_o = bool(fo or eo1)
            o1, ox, o2 = (fo[0], fo[1], fo[2]) if fo else (eo1 or 1.85, eox or 3.50, eo2 or 4.20)
            a = analyze_fixture(df_use, fh, fa, o1, ox, o2); r = a["_raw"]
            dtag = "Stats" if r["reliable"] else ("Odds" if has_o else "NoData")
            res.append(_pack_scan(lname, dt, a, has_o, o1, ox, o2, dtag))
    return sorted(res, key=lambda x: (1 if x["Reliable"] else 0, x["Prob"], x["SafeProb"]), reverse=True)

def scan_goal_date_games(date_iso, gkey, odds_dict, selected_leagues=None, deep_history=True, max_leagues=25):
    games, err = load_goal_by_date(date_iso, gkey)
    if err: return [], err
    up = [g for g in games if not g.get("IsFinished")]
    if selected_leagues: up = [g for g in up if g["League"] in selected_leagues]
    ldfs, bc = {}, {}
    if deep_history:
        lids, seen = [], set()
        for g in up:
            lid = g.get("LeagueId")
            if lid and lid not in seen and find_odds(g["Home"], g["Away"], odds_dict): seen.add(lid); lids.append(lid)
        for g in up:
            lid = g.get("LeagueId")
            if lid and lid not in seen: seen.add(lid); lids.append(lid)
        for lid in lids[:max_leagues]: ldfs[lid] = load_goal_results_fast(lid, gkey)
    res = []
    for g in up:
        lgn = g["League"]
        if lgn not in bc: bc[lgn] = _match_builtin_df(lgn)
        df_h = bc[lgn] if not bc[lgn].empty else ldfs.get(g.get("LeagueId"), pd.DataFrame())
        fo = find_odds(g["Home"], g["Away"], odds_dict); has_o = bool(fo)
        o1, ox, o2 = (fo[0], fo[1], fo[2]) if fo else (1.85, 3.50, 4.20)
        a = analyze_fixture(df_h, g["Home"], g["Away"], o1, ox, o2); r = a["_raw"]
        dtag = "Stats" if r["reliable"] else ("Odds" if has_o else "NoData")
        res.append(_pack_scan(lgn, g["DateTime"], a, has_o, o1, ox, o2, dtag, g.get("LogoH", ""), g.get("LogoA", ""), g.get("DateWAT", ""), g.get("TimeWAT", "")))
    return sorted(res, key=lambda x: (1 if x["Reliable"] else (0.5 if x["Data"]=="Odds" else 0), x["Conf"], x["SafeProb"]), reverse=True), ""

def scan_apifootball_date_games(date_iso, af_key, odds_dict):
    games, err = load_apifootball_by_date(date_iso, af_key)
    if err: return [], err
    up = [g for g in games if not g.get("IsFinished")]
    bc, res = {}, []
    for g in up:
        lgn = g["League"]
        if lgn not in bc: bc[lgn] = _match_builtin_df(lgn)
        fo = find_odds(g["Home"], g["Away"], odds_dict); has_o = bool(fo)
        o1, ox, o2 = (fo[0], fo[1], fo[2]) if fo else (1.85, 3.50, 4.20)
        a = analyze_fixture(bc[lgn], g["Home"], g["Away"], o1, ox, o2); r = a["_raw"]
        dtag = "Stats" if r["reliable"] else ("Odds" if has_o else "NoData")
        res.append(_pack_scan(lgn, g["DateTime"], a, has_o, o1, ox, o2, dtag, g.get("LogoH", ""), g.get("LogoA", ""), g.get("DateWAT", ""), g.get("TimeWAT", "")))
    return sorted(res, key=lambda x: (1 if x["Reliable"] else (0.5 if x["Data"]=="Odds" else 0), x["Conf"], x["SafeProb"]), reverse=True), ""

def run_autonomous_nl_query(prov, key, cmd_text, gkey="", odds_dict=None, af_key="", active_games=None):
    cmd_lower = str(cmd_text or "").lower()
    target_date = parse_command_date(cmd_lower)
    pool = active_games or []

    # If active fixtures don't match the requested date or are empty, retrieve automatically
    if not pool or "tomorrow" in cmd_lower or "yesterday" in cmd_lower:
        if gkey:
            pool, _ = scan_goal_date_games(target_date, gkey, odds_dict, None, True, 20)
        elif af_key:
            pool, _ = scan_apifootball_date_games(target_date, af_key, odds_dict)
        else:
            pool = scan_selected_leagues(list(SCAN_LEAGUES.keys())[:10], odds_dict)

    response = command_ai_multi(prov, key, pool, cmd_text)
    return pool, response, target_date

@st.cache_data(ttl=3600, show_spinner=False)
def backtest_league_markets(df, sample_n=40):
    if df.empty or len(df) < 35: return []
    start = max(25, len(df) - sample_n)
    stats = {"Double Chance (1X/X2)":[0,0],"Over 1.5 Goals":[0,0],"Over 2.5 Goals":[0,0],"BTTS (GG/NG)":[0,0],"Match Result (1X2)":[0,0]}
    has_ht, has_c = "HTHG" in df.columns and "HTAG" in df.columns, "HC" in df.columns and "AC" in df.columns
    if has_ht: stats["1H Over 0.5"] = [0, 0]
    if has_c: stats["Corners Over 8.5"] = [0, 0]
    for i in range(start, len(df)):
        hist, r = df.iloc[:i], df.iloc[i]
        a = analyze_fixture(hist, r["HomeTeam"], r["AwayTeam"]); raw = a["_raw"]; mkts = raw["mkts"]
        hg, ag = int(r["FTHG"]), int(r["FTAG"]); tot = hg + ag
        dc = "1X" if mkts["1X"] >= mkts["X2"] else "X2"
        stats["Double Chance (1X/X2)"][1] += 1
        if (dc=="1X" and hg>=ag) or (dc=="X2" and ag>=hg): stats["Double Chance (1X/X2)"][0] += 1
        stats["Over 1.5 Goals"][1] += 1
        if tot > 1: stats["Over 1.5 Goals"][0] += 1
        stats["Over 2.5 Goals"][1] += 1
        if (mkts["Over 2.5"]>=0.52 and tot>2) or (mkts["Over 2.5"]<0.52 and tot<3): stats["Over 2.5 Goals"][0] += 1
        stats["BTTS (GG/NG)"][1] += 1
        if (mkts["BTTS Yes"]>=0.52 and hg>0 and ag>0) or (mkts["BTTS Yes"]<0.52 and (hg==0 or ag==0)): stats["BTTS (GG/NG)"][0] += 1
        bp = max(["1","X","2"], key=lambda k: {"1":raw["p1"],"X":raw["px"],"2":raw["p2"]}[k])
        stats["Match Result (1X2)"][1] += 1
        if (bp=="1" and hg>ag) or (bp=="2" and ag>hg) or (bp=="X" and hg==ag): stats["Match Result (1X2)"][0] += 1
        if has_ht and "1H Over 0.5" in mkts and pd.notna(r["HTHG"]) and pd.notna(r["HTAG"]):
            stats["1H Over 0.5"][1] += 1
            if (int(r["HTHG"]) + int(r["HTAG"])) > 0: stats["1H Over 0.5"][0] += 1
        if has_c and "Corners Over 8.5" in mkts and pd.notna(r["HC"]) and pd.notna(r["AC"]):
            stats["Corners Over 8.5"][1] += 1
            if (float(r["HC"]) + float(r["AC"])) > 8.5: stats["Corners Over 8.5"][0] += 1
    out = [{"Market": k, "Won": v[0], "Tested": v[1], "Accuracy": round(v[0]/v[1]*100, 1)} for k, v in stats.items() if v[1] > 0]
    return sorted(out, key=lambda x: x["Accuracy"], reverse=True)

def auto_settle_pending_bets(gkey="", af_key=""):
    bdf = load_bets()
    if bdf.empty: return 0
    pend = bdf[bdf["status"] == "Pending"]
    if pend.empty: return 0
    dates = [str(r.get("match_date") or str(r["date"])[:10]) for _, r in pend.iterrows()]
    scores = fetch_finished_scores_map(dates, gkey, af_key)
    settled = 0
    for _, r in pend.iterrows():
        parts = str(r["match_name"]).split(" vs ")
        if len(parts) != 2: continue
        sc = find_odds(parts[0], parts[1], {k: v for k, v in scores.items()})
        if sc:
            st_res = grade_pick(r["tip"], sc[0], sc[1])
            if st_res in ("Won", "Lost", "Void"):
                update_bet(int(r["id"]), st_res)
                settled += 1
    return settled
