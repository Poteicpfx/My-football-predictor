import numpy as np
import pandas as pd
from scipy.stats import poisson
from data_sources import *

def conf_tier(prob_pct):
    if prob_pct >= 75: return "High"
    if prob_pct >= 60: return "Medium"
    if prob_pct >= 45: return "Low"
    return "Insufficient Data"

def compute_standings(df):
    if df.empty or "HomeTeam" not in df.columns or "FTHG" not in df.columns:
        return {}
    df_curr = df
    if "Season" in df.columns:
        df_curr = df[df["Season"] == df["Season"].max()]
    elif "DateParsed" in df.columns and df["DateParsed"].notna().any():
        md = df["DateParsed"].dropna().max()
        cut = pd.Timestamp(year=md.year if md.month >= 7 else md.year - 1, month=7, day=1)
        sub = df[df["DateParsed"] >= cut]
        df_curr = sub if len(sub) >= 15 else df[df["DateParsed"] >= pd.Timestamp(year=md.year, month=1, day=1)]
    tbl = {}
    for _, r in df_curr.iterrows():
        h, a, hg, ag = r["HomeTeam"], r["AwayTeam"], r["FTHG"], r["FTAG"]
        for tm in (h, a):
            if tm not in tbl: tbl[tm] = {"pts": 0, "mp": 0, "gf": 0, "ga": 0, "gd": 0}
        tbl[h]["mp"] += 1; tbl[a]["mp"] += 1
        tbl[h]["gf"] += hg; tbl[h]["ga"] += ag; tbl[a]["gf"] += ag; tbl[a]["ga"] += hg
        tbl[h]["gd"] += (hg - ag); tbl[a]["gd"] += (ag - hg)
        if hg > ag: tbl[h]["pts"] += 3
        elif hg == ag: tbl[h]["pts"] += 1; tbl[a]["pts"] += 1
        else: tbl[a]["pts"] += 3
    ranked = sorted(tbl.keys(), key=lambda t: (tbl[t]["pts"], tbl[t]["gd"], tbl[t]["gf"]), reverse=True)
    res = {}
    for rk, t in enumerate(ranked, 1):
        s = tbl[t]
        b = "#" + str(rk) + " (" + str(s["pts"]) + " pts | " + str(s["mp"]) + " MP | GD " + "{:+d}".format(s["gd"]) + ")"
        res[t] = {"pos": rk, "pts": s["pts"], "mp": s["mp"], "gd": s["gd"], "badge": b}
    return res

def get_metrics(df, team, venue="all", last_n=10):
    base = {"n":0,"form":"-","gf":1.25,"ga":1.25,"o15":60,"o25":45,"btts":50,"power":50.0,"ht_n":0,"ht_gf":0.0,"ht_ga":0.0,"sh_gf":0.0,"sh_ga":0.0,"c_n":0,"c_for":0.0,"c_ag":0.0,"cd_n":0,"cd_for":0.0,"cd_ag":0.0,"s_n":0,"sh_for":0.0,"sot_for":0.0}
    if df.empty: return base
    g = df[df["HomeTeam"]==team].tail(last_n) if venue=="home" else (df[df["AwayTeam"]==team].tail(last_n) if venue=="away" else df[(df["HomeTeam"]==team)|(df["AwayTeam"]==team)].tail(last_n))
    if g.empty: return base
    fm, gft, gat, o15, o25, bt, pts = [], 0, 0, 0, 0, 0, 0
    ht_n = hgf = hga = shgf = shga = 0
    c_n = cf = ca = cd_n = cdf = cda = s_n = sf = sotf = 0
    has_ht = "HTHG" in g.columns and "HTAG" in g.columns
    has_c = "HC" in g.columns and "AC" in g.columns
    has_cd = "HY" in g.columns and "AY" in g.columns
    has_s = "HS" in g.columns and "HST" in g.columns
    for _, r in g.iterrows():
        ih = r["HomeTeam"] == team
        gf, ga = (r["FTHG"], r["FTAG"]) if ih else (r["FTAG"], r["FTHG"])
        gft += gf; gat += ga; tot = gf + ga
        if gf > ga: fm.append("W"); pts += 3
        elif gf == ga: fm.append("D"); pts += 1
        else: fm.append("L")
        if tot > 1: o15 += 1
        if tot > 2: o25 += 1
        if gf > 0 and ga > 0: bt += 1
        if has_ht and pd.notna(r["HTHG"]) and pd.notna(r["HTAG"]):
            ht_n += 1
            f_h = int(r["HTHG"]) if ih else int(r["HTAG"])
            a_h = int(r["HTAG"]) if ih else int(r["HTHG"])
            hgf += f_h; hga += a_h; shgf += max(0, gf - f_h); shga += max(0, ga - a_h)
        if has_c and pd.notna(r["HC"]) and pd.notna(r["AC"]):
            c_n += 1; cf += float(r["HC"] if ih else r["AC"]); ca += float(r["AC"] if ih else r["HC"])
        if has_cd and pd.notna(r["HY"]) and pd.notna(r["AY"]):
            cd_n += 1
            hr = float(r["HR"]) if ("HR" in g.columns and pd.notna(r["HR"])) else 0.0
            ar = float(r["AR"]) if ("AR" in g.columns and pd.notna(r["AR"])) else 0.0
            cdf += float(r["HY"] if ih else r["AY"]) + (hr if ih else ar)
            cda += float(r["AY"] if ih else r["HY"]) + (ar if ih else hr)
        if has_s and pd.notna(r["HS"]) and pd.notna(r["HST"]):
            s_n += 1; sf += float(r["HS"] if ih else r["AS"]); sotf += float(r["HST"] if ih else r["AST"])
    n = len(g); sgf, sga = (gft + 2.5)/(n + 2.0), (gat + 2.5)/(n + 2.0)
    pwr = float(np.clip((pts/(n*3))*60 + (sgf - sga)*12 + 20, 15, 90))
    return {"n":n,"form":"".join(fm[-5:]),"gf":round(sgf,2),"ga":round(sga,2),"o15":round(o15/n*100),"o25":round(o25/n*100),"btts":round(bt/n*100),"power":round(pwr,1),
            "ht_n":ht_n,"ht_gf":round(hgf/ht_n,2) if ht_n else 0.0,"ht_ga":round(hga/ht_n,2) if ht_n else 0.0,"sh_gf":round(shgf/ht_n,2) if ht_n else 0.0,"sh_ga":round(shga/ht_n,2) if ht_n else 0.0,
            "c_n":c_n,"c_for":round(cf/c_n,2) if c_n else 0.0,"c_ag":round(ca/c_n,2) if c_n else 0.0,
            "cd_n":cd_n,"cd_for":round(cdf/cd_n,2) if cd_n else 0.0,"cd_ag":round(cda/cd_n,2) if cd_n else 0.0,
            "s_n":s_n,"sh_for":round(sf/s_n,1) if s_n else 0.0,"sot_for":round(sotf/s_n,1) if s_n else 0.0}

def get_h2h(df, h, a):
    if df.empty: return pd.DataFrame()
    q = df[((df["HomeTeam"]==h)&(df["AwayTeam"]==a))|((df["HomeTeam"]==a)&(df["AwayTeam"]==h))].tail(5)
    return pd.DataFrame() if q.empty else q[["Date","HomeTeam","FTHG","FTAG","AwayTeam"]].iloc[::-1]

def dixon_coles_weight(i, j, eh, ea, rho=-0.08):
    if i == 0 and j == 0: return max(0.1, 1.0 - eh * ea * rho)
    if i == 0 and j == 1: return max(0.1, 1.0 + eh * rho)
    if i == 1 and j == 0: return max(0.1, 1.0 + ea * rho)
    if i == 1 and j == 1: return max(0.1, 1.0 - rho)
    return 1.0

def analyze_fixture(df, home, away, o1=1.85, ox=3.50, o2=4.20):
    st_tbl = compute_standings(df)
    h_pos = st_tbl.get(home, {}).get("badge", "Pos: N/A")
    a_pos = st_tbl.get(away, {}).get("badge", "Pos: N/A")
    h10, a10 = get_metrics(df, home, "all", 10), get_metrics(df, away, "all", 10)
    h5, a5 = get_metrics(df, home, "home", 5), get_metrics(df, away, "away", 5)
    if h5["form"] == "-" and h10["form"] != "-": h5 = h10
    if a5["form"] == "-" and a10["form"] != "-": a5 = a10
    ahg = max(float(df["FTHG"].mean()), 0.6) if not df.empty else 1.35
    aag = max(float(df["FTAG"].mean()), 0.5) if not df.empty else 1.15

    if h5["form"] == "-" and a5["form"] == "-" and o1 > 1.01 and ox > 1.01 and o2 > 1.01:
        si = (1/o1) + (1/ox) + (1/o2)
        eh = float(np.clip(0.85 + ((1/o1)/si)*1.55, 0.6, 2.75))
        ea = float(np.clip(0.70 + ((1/o2)/si)*1.45, 0.5, 2.50))
    else:
        reh = ((h5["gf"]*0.55 + h10["gf"]*0.45)/ahg) * ((a5["ga"]*0.55 + a10["ga"]*0.45)/ahg) * ahg
        rea = ((a5["gf"]*0.55 + a10["gf"]*0.45)/aag) * ((h5["ga"]*0.55 + h10["ga"]*0.45)/aag) * aag
        eh = float(np.clip(reh*0.72 + ahg*0.28, 0.55, 2.85))
        ea = float(np.clip(rea*0.72 + aag*0.28, 0.45, 2.55))

    mat = np.zeros((7, 7))
    for i in range(7):
        for j in range(7):
            mat[i, j] = poisson.pmf(i, eh) * poisson.pmf(j, ea) * dixon_coles_weight(i, j, eh, ea)
    mat = mat / np.sum(mat)

    p1 = min(float(np.sum(np.tril(mat,-1))), 0.78)
    px = float(np.sum(np.diag(mat)))
    p2 = min(float(np.sum(np.triu(mat,1))), 0.78)
    tot = p1 + px + p2; p1, px, p2 = p1/tot, px/tot, p2/tot
    p1x, px2, p12 = p1 + px, p2 + px, p1 + p2
    dnb1 = p1 / max(p1 + p2, 0.01)
    dnb2 = p2 / max(p1 + p2, 0.01)

    # Goal probabilities
    po05 = float(sum(mat[i,j] for i in range(7) for j in range(7) if i+j > 0))
    po15 = float(sum(mat[i,j] for i in range(7) for j in range(7) if i+j > 1))
    po25 = float(sum(mat[i,j] for i in range(7) for j in range(7) if i+j > 2))
    po35 = float(sum(mat[i,j] for i in range(7) for j in range(7) if i+j > 3))
    pu15 = 1.0 - po15
    pu25 = 1.0 - po25
    pu35 = 1.0 - po35
    pbtts = float(sum(mat[i,j] for i in range(1,7) for j in range(1,7)))
    png = 1.0 - pbtts

    # Team individual goals
    p_h_ov05 = 1.0 - float(poisson.cdf(0, eh))
    p_a_ov05 = 1.0 - float(poisson.cdf(0, ea))
    p_h_ov15 = 1.0 - float(poisson.cdf(1, eh))
    p_a_ov15 = 1.0 - float(poisson.cdf(1, ea))

    # All Core Markets Map
    mkts = {
        "Home Win (1)": p1, "Draw (X)": px, "Away Win (2)": p2,
        "1X": p1x, "X2": px2, "12": p12,
        "DNB 1": dnb1, "DNB 2": dnb2,
        "Over 0.5": po05, "Over 1.5": po15, "Over 2.5": po25, "Over 3.5": po35,
        "Under 1.5": pu15, "Under 2.5": pu25, "Under 3.5": pu35,
        "BTTS Yes": pbtts, "BTTS No": png,
        "Home Team Over 0.5": p_h_ov05, "Away Team Over 0.5": p_a_ov05,
        "Home Team Over 1.5": p_h_ov15, "Away Team Over 1.5": p_a_ov15,
        "Asian Handicap Home -0.5": p1, "Asian Handicap Away +0.5": p1x,
        "Asian Handicap Away -0.5": p2, "Asian Handicap Home +0.5": px2,
    }

    # 1st-Half & 2nd-Half Goals
    ht_exp = max(0.40, (eh + ea) * 0.44)
    sh_exp = max(0.45, (eh + ea) * 0.56)
    if h10["ht_n"] >= 4 and a10["ht_n"] >= 4:
        obs_ht = (h10["ht_gf"] + a10["ht_ga"] + a10["ht_gf"] + h10["ht_ga"]) / 2.0
        ht_exp = max(0.35, obs_ht * 0.65 + ht_exp * 0.35)
    mkts["1H Over 0.5"] = 1.0 - float(poisson.cdf(0, ht_exp))
    mkts["1H Over 1.5"] = 1.0 - float(poisson.cdf(1, ht_exp))
    mkts["2H Over 0.5"] = 1.0 - float(poisson.cdf(0, sh_exp))

    # Half-Time 1X2
    ht_h_exp = max(0.20, eh * 0.44)
    ht_a_exp = max(0.20, ea * 0.44)
    p_ht1 = 1.0 - float(poisson.cdf(0, ht_h_exp))
    p_ht2 = 1.0 - float(poisson.cdf(0, ht_a_exp))
    p_htx = max(0.25, 1.0 - abs(p_ht1 - p_ht2) * 0.6)
    mkts["HT 1"] = p_ht1 * 0.45
    mkts["HT X"] = p_htx * 0.50
    mkts["HT 2"] = p_ht2 * 0.45

    # Corner Markets
    c_exp = ht_cexp = None
    if h10["c_n"] >= 4 and a10["c_n"] >= 4:
        hc_src = h5 if h5["c_n"] >= 3 else h10
        ac_src = a5 if a5["c_n"] >= 3 else a10
        h_cexp = max(1.5, (hc_src["c_for"] + ac_src["c_ag"]) / 2.0)
        a_cexp = max(1.5, (ac_src["c_for"] + hc_src["c_ag"]) / 2.0)
        c_exp = h_cexp + a_cexp
        ht_cexp = c_exp * 0.465
        for k in [6, 7, 8, 9, 10]:
            mkts[f"Corners Over {k}.5"] = 1.0 - float(poisson.cdf(k, c_exp))
            mkts[f"Corners Under {k}.5"] = float(poisson.cdf(k, c_exp))
        mkts["Home Corners Over 3.5"] = 1.0 - float(poisson.cdf(3, h_cexp))
        mkts["Home Corners Over 4.5"] = 1.0 - float(poisson.cdf(4, h_cexp))
        mkts["Away Corners Over 3.5"] = 1.0 - float(poisson.cdf(3, a_cexp))
        mkts["Away Corners Over 4.5"] = 1.0 - float(poisson.cdf(4, a_cexp))
        mkts["1H Corners Over 3.5"] = 1.0 - float(poisson.cdf(3, ht_cexp))
        mkts["1H Corners Over 4.5"] = 1.0 - float(poisson.cdf(4, ht_cexp))

    # Cards
    cd_exp = None
    if h10["cd_n"] >= 4 and a10["cd_n"] >= 4:
        cd_exp = max(1.0, (h10["cd_for"] + a10["cd_ag"] + a10["cd_for"] + h10["cd_ag"]) / 2.0)
        mkts["Cards Over 3.5"] = 1.0 - float(poisson.cdf(3, cd_exp))
        mkts["Cards Over 4.5"] = 1.0 - float(poisson.cdf(4, cd_exp))

    ts = [str(np.unravel_index(k,mat.shape)[0])+":"+str(np.unravel_index(k,mat.shape)[1])+" ("+"{:.0f}".format(mat.ravel()[k]*100)+"%)" for k in np.argsort(mat.ravel())[::-1][:3]]
    bp = max(["1","X","2"], key=lambda k: mkts[{"1":"Home Win (1)","X":"Draw (X)","2":"Away Win (2)"}[k]])
    bpr = {"1":p1,"X":px,"2":p2}[bp]
    if bp == "1" and bpr < 0.54 and p1x >= 0.70: tip, cp, mkt = "1X", p1x, "Double Chance"
    elif bp == "2" and bpr < 0.54 and px2 >= 0.70: tip, cp, mkt = "X2", px2, "Double Chance"
    else: tip, cp, mkt = bp, bpr, "Match Result (1X2)"
    conf = int(np.clip(round((cp - 0.28)/0.52*9 + 1), 1, 10))
    safes = {"1X":p1x,"X2":px2,"12":p12,"Over 1.5":po15,"Under 3.5":pu35}
    sn = max(safes, key=safes.get); sp_v = safes[sn]
    combo = ("1 & Over 1.5" if (p1>=0.54 and po15>=0.68) else ("2 & Over 1.5" if (p2>=0.54 and po15>=0.68) else ("1X & Under 3.5" if (p1x>=0.72 and pu35>=0.65) else ("X2 & Under 3.5" if (px2>=0.72 and pu35>=0.65) else ("Over 2.5 & BTTS" if (po25>=0.54 and pbtts>=0.54) else f"{tip} & {'Over 1.5' if po15>=0.65 else 'Under 3.5'}")))))
    evs = {"1":p1*o1-1,"X":px*ox-1,"2":p2*o2-1}; bevs = max(evs, key=evs.get); bev = evs[bevs]
    risks = []
    if h10["n"] < 4 or a10["n"] < 4: risks.append("Insufficient data (<4 games in database)")
    if px >= 0.28: risks.append("Elevated draw probability")
    if abs(h5["power"] - a5["power"]) <= 12: risks.append("Closely matched teams")
    if not risks: risks.append("Standard match variance")
    tier = conf_tier(round(cp * 100))

    badge_1h = f"1H Ov 0.5: {mkts['1H Over 0.5']*100:.0f}%"
    badge_corn = f"1H Corn Ov 3.5: {mkts['1H Corners Over 3.5']*100:.0f}%" if ht_cexp else (f"Corn Ov 8.5: {mkts['Corners Over 8.5']*100:.0f}%" if c_exp else "-")
    verdict = f"{home} [{h_pos}] vs {away} [{a_pos}] | xG {eh:.2f}-{ea:.2f} | 1H Exp {ht_exp:.2f}G | Safest: {sn} ({sp_v*100:.0f}%)"

    return {
        "Match": f"{home} vs {away}", "Market": mkt, "Tip": tip, "Prob": round(cp*100), "Tier": tier,
        "Conf": conf, "Safest": f"{sn} ({sp_v*100:.0f}%)", "Combo": combo, "1": o1, "X": ox, "2": o2,
        "O/U 2.5": f"{'Over' if po25>=0.52 else 'Under'} ({po25*100:.0f}%)", "BTTS": f"{pbtts*100:.0f}%",
        "1H Ov 0.5": badge_1h, "Corners": badge_corn,
        "Score": ts[0].split(" ")[0], "Risks": " • ".join(risks),
        "_raw": {
            "home":home,"away":away,"eh":eh,"ea":ea,"h_pos":h_pos,"a_pos":a_pos,
            "p1":p1,"px":px,"p2":p2,"p1x":p1x,"px2":px2,"p12":p12,"dnb1":dnb1,"dnb2":dnb2,
            "po05":po05,"po15":po15,"po25":po25,"po35":po35,"pu15":pu15,"pu25":pu25,"pu35":pu35,
            "pbtts":pbtts,"png":png,"mkts":mkts,"ht_exp":ht_exp,"c_exp":c_exp,"ht_cexp":ht_cexp,
            "top_scores":ts,"verdict":verdict,"ev":evs,"h5":h5,"a5":a5,"h10":h10,"a10":a10,
            "sprob":sp_v,"bev":bev,"bevs":bevs,"cp":cp,"reliable":(h10["n"]>=4 and a10["n"]>=4)
        },
    }
