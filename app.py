import streamlit as st
import pandas as pd
from datetime import datetime
import predictor as pr
import sporty_helper as sh
import ui_tabs as ut

st.set_page_config(page_title="World Football Predictor Pro", page_icon="⚽", layout="wide")
st.markdown("""<style>
html, body, [data-testid="stAppViewContainer"], section.main {
    background: radial-gradient(circle at 18% 15%,rgba(16,185,129,0.18),transparent 42%),
                radial-gradient(circle at 85% 20%,rgba(56,189,248,0.14),transparent 40%),
                linear-gradient(145deg,#040d0a 0%,#091722 50%,#050c14 100%);
    color: #f1f5f9;
    overflow-y: auto !important;
}
.block-container { max-width: 100%; padding-top: 1.2rem; padding-bottom: 12rem !important; }
[data-testid="stHeader"]{background:rgba(4,13,10,0.65);backdrop-filter:blur(10px);}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#06131a 0%,#081c18 100%);border-right:1px solid rgba(16,185,129,0.3);}
.hero-banner{background:linear-gradient(120deg,rgba(16,185,129,0.22),rgba(15,23,42,0.90));border:1px solid rgba(52,211,153,0.45);border-radius:14px;padding:14px 18px;margin-bottom:12px;box-shadow:0 4px 18px rgba(0,0,0,0.35);}
.glass-card{background:rgba(10,22,30,0.90);border:1px solid rgba(52,211,153,0.32);border-radius:12px;padding:13px 16px;margin-bottom:11px;width:100%;box-sizing:border-box;overflow-wrap:break-word;}
.mcard{background:rgba(10,22,30,0.92);border:1px solid rgba(52,211,153,0.28);border-left:5px solid #10b981;border-radius:12px;padding:12px 15px;margin-bottom:10px;width:100%;box-sizing:border-box;overflow-wrap:break-word;box-shadow:0 3px 12px rgba(0,0,0,0.25);}
.mmeta{font-size:0.78rem;font-weight:600;color:#94a3b8;margin-bottom:4px;}
.mtitle{font-size:1.06rem;font-weight:800;color:#ffffff;margin-bottom:6px;}
.mfoot{font-size:0.83rem;color:#e2e8f0;margin-top:6px;line-height:1.4;}
.prow{display:flex;flex-wrap:wrap;align-items:center;gap:7px;margin:5px 0;}
.p-green{background:rgba(16,185,129,0.22);color:#4ade80;border:1px solid rgba(16,185,129,0.55);border-radius:999px;padding:3px 11px;font-size:0.80rem;font-weight:800;}
.p-blue{background:rgba(56,189,248,0.20);color:#38bdf8;border:1px solid rgba(56,189,248,0.50);border-radius:999px;padding:3px 11px;font-size:0.80rem;font-weight:800;}
.p-gold{background:rgba(245,158,11,0.20);color:#fbbf24;border:1px solid rgba(245,158,11,0.50);border-radius:999px;padding:3px 11px;font-size:0.80rem;font-weight:800;}
.p-muted{background:rgba(148,163,184,0.16);color:#cbd5e1;border-radius:999px;padding:3px 10px;font-size:0.77rem;font-weight:600;}
[data-testid="stMetric"]{background:rgba(12,27,36,0.92);border:1px solid rgba(52,211,153,0.30);border-radius:10px;padding:10px 12px;}
[data-testid="stMetricLabel"]{font-weight:700 !important;color:#94a3b8 !important;}
[data-testid="stMetricValue"]{font-weight:800 !important;color:#f8fafc !important;}
.stButton>button{background:linear-gradient(90deg,#059669,#10b981);color:#fff;border:none;border-radius:8px;font-weight:800;font-size:0.86rem;}
div[data-testid="stRadio"]>div[role="radiogroup"]{gap:8px;flex-wrap:wrap;}
</style>""", unsafe_allow_html=True)

pr.init_db()
prefs = pr.load_state("prefs", {})
if "daily_list" not in st.session_state: st.session_state.daily_list = pr.load_state("daily_list", [])
if "ai_messages" not in st.session_state: st.session_state.ai_messages = pr.load_state("ai_messages", [])
if "cmd_result" not in st.session_state: st.session_state.cmd_result = pr.load_state("cmd_result", "")
if "cmd_games" not in st.session_state: st.session_state.cmd_games = pr.load_state("cmd_games", [])

def _safe_news(h, a, lg="", eid="", fid="", afk=""):
    fn = getattr(pr, "load_team_news_and_lineup", None)
    return fn(h, a, lg, eid, fid, afk) if fn else {"headlines": [], "lineups": [], "injuries": []}

def _show_news_box(news):
    if news["injuries"] or news["lineups"] or news["headlines"]:
        pts = []
        if news["injuries"]: pts.append("<b>🚑 Key Injuries:</b> " + " · ".join(news["injuries"]))
        if news["lineups"]: pts.append("<b>📋 Starting Lineups:</b> " + " · ".join(news["lineups"]))
        if news["headlines"]: pts.append("<b>📰 Pre-Match News:</b> " + " · ".join(news["headlines"]))
        st.markdown('<div class="glass-card">' + "<br>".join(pts) + '</div>', unsafe_allow_html=True)

# --- SIDEBAR ---
st.sidebar.header("🔑 **API Connections**")
gkey = st.sidebar.text_input("GOAL API Key (1,000+ Leagues)", value=pr.get_secret("GOAL_API_KEY", prefs.get("gkey", "")), type="password")
okey = st.sidebar.text_input("The Odds API Key (Bookie Odds)", value=pr.get_secret("ODDS_API_KEY", prefs.get("okey", "")), type="password")
af_key = st.sidebar.text_input("API-Football Key (Optional)", value=pr.get_secret("API_FOOTBALL_KEY", prefs.get("af_key", "")), type="password")

st.sidebar.divider()
st.sidebar.header("🌍 **League Source**")
modes = ["🏆 UEFA, CAF, AFC, FIFA & Cups", "⚽ 30 Global Leagues", "🔎 All 1,000+ Leagues (GOAL API)"]
sm = prefs.get("mode", modes[0])
mode = st.sidebar.radio("Category", modes, index=modes.index(sm) if sm in modes else 0)

df_league, upcoming_fixtures, selected_comp, load_err = pd.DataFrame(), [], "", ""
if mode == modes[0]:
    ks = list(pr.ESPN_CUPS.keys()); sc = prefs.get("comp", ks[0])
    selected_comp = st.sidebar.selectbox("Tournament", ks, index=ks.index(sc) if sc in ks else 0)
    custom = st.sidebar.text_input("Or ESPN slug", placeholder="eng.1, esp.1")
    slug = custom.strip() if custom.strip() else pr.ESPN_CUPS[selected_comp]
    if custom.strip(): selected_comp = f"Custom ({slug})"
    df_league, upcoming_fixtures, load_err = pr.load_espn(slug)
elif mode == modes[1]:
    all_l = {**pr.MAIN_LEAGUES, **pr.WORLD_LEAGUES}; ks = list(all_l.keys()); sc = prefs.get("comp", ks[0])
    selected_comp = st.sidebar.selectbox("League", ks, index=ks.index(sc) if sc in ks else 0)
    code = all_l[selected_comp]
    df_league, upcoming_fixtures, load_err = pr.load_main_csv(code) if selected_comp in pr.MAIN_LEAGUES else pr.load_world_csv(code)
else:
    presets = ["Custom Search", "Copa del Rey", "CAF Champions League", "NPFL", "UEFA Champions League", "UEFA Europa League"]
    qp = st.sidebar.selectbox("Presets", presets)
    sq = st.sidebar.text_input("Search Competition", value=prefs.get("sq", "Premier League") if qp == "Custom Search" else qp)
    if gkey and sq:
        found = pr.search_goal_leagues(sq, gkey)
        if found:
            opts = {f"{x.get('name')} ({(x.get('country') or {}).get('name', 'Intl')})": x.get("id") for x in found}
            oks = list(opts.keys()); sc = prefs.get("comp", oks[0])
            selected_comp = st.sidebar.selectbox("Pick Competition", oks, index=oks.index(sc) if sc in oks else 0)
            df_league, upcoming_fixtures, load_err = pr.load_goal_fixtures(opts[selected_comp], gkey)
        else: st.sidebar.warning("No competition matched.")
    else: st.sidebar.info("Enter GOAL API Key above.")

st.sidebar.divider()
st.sidebar.header("🤖 **AI Analyst Engine**")
ai_provs = ["Built-in Smart Advisor (No Key)", "Groq (Free AI)", "Google Gemini (Free AI)"]
sp = prefs.get("ai_prov", ai_provs[0])
ai_prov = st.sidebar.selectbox("AI Engine", ai_provs, index=ai_provs.index(sp) if sp in ai_provs else 0)
sec_ai = pr.get_secret("GROQ_API_KEY") if ai_prov == "Groq (Free AI)" else (pr.get_secret("GEMINI_API_KEY") if ai_prov == "Google Gemini (Free AI)" else "")
ai_key = st.sidebar.text_input("Free AI Key", value=sec_ai, type="password") if ai_prov != ai_provs[0] else ""
odds_events, odds_dict, odds_err = pr.load_the_odds_api(okey)

# --- HEADER & NAV ---
wat_now = pr.get_wat_now().strftime("%Y-%m-%d %H:%M WAT")
st.markdown(f'<div class="hero-banner"><h2 style="margin:0;color:#ffffff;font-weight:800;">⚽ AI Football Betting Intelligence</h2><div style="color:#a7f3d0;font-size:0.86rem;font-weight:600;">Nigeria Time: {wat_now} · All Markets · 1H Goals & Corners · Autonomous AI</div></div>', unsafe_allow_html=True)

TABS = ["📅 By Date", "🔍 League", "🤖 AI Commander", "🎟️ Ticket Generator", "📒 Tracker"]
url_tab = st.query_params.get("tab", "")
def_tab = url_tab if url_tab in TABS else prefs.get("active_tab", TABS[0])
if def_tab not in TABS: def_tab = TABS[0]
active_tab = st.radio("Nav", TABS, index=TABS.index(def_tab), horizontal=True, label_visibility="collapsed", key="nav_radio")
if active_tab != prefs.get("active_tab") or url_tab != active_tab:
    prefs["active_tab"] = active_tab
    st.query_params["tab"] = active_tab
    pr.save_state("prefs", prefs)
st.divider()

if active_tab == "📅 By Date":
    dc1, dc2, dc3 = st.columns([1.2, 2, 0.8])
    try: def_dt = datetime.strptime(prefs.get("dt_str", ""), "%Y-%m-%d").date()
    except Exception: def_dt = pr.get_wat_now().date()
    picked_date = dc1.date_input("Match Date (WAT)", value=def_dt)
    feeds = ["🌍 Major Games (ESPN Free)", "🔎 All 1,000+ Leagues (GOAL API)", "⚡ Global Fixtures (API-Football)", "💎 Live Bookie Card (The Odds API)"]
    sf = prefs.get("dt_feed", feeds[0])
    date_feed = dc2.selectbox("Date Feed", feeds, index=feeds.index(sf) if sf in feeds else 0)
    if dc3.button("🔄 Refresh"): st.cache_data.clear(); st.rerun()
    if picked_date.strftime("%Y-%m-%d") != prefs.get("dt_str") or date_feed != prefs.get("dt_feed"):
        prefs["dt_str"], prefs["dt_feed"] = picked_date.strftime("%Y-%m-%d"), date_feed
        pr.save_state("prefs", prefs)

    date_games, d_err = [], ""
    if date_feed.startswith("🌍"): date_games, d_err = pr.load_espn_by_date(picked_date.strftime("%Y%m%d"))
    elif date_feed.startswith("🔎"):
        date_games, d_err = pr.load_goal_by_date(picked_date.strftime("%Y-%m-%d"), gkey) if gkey else ([], "Add GOAL API Key in Sidebar/Secrets.")
    elif date_feed.startswith("⚡"):
        date_games, d_err = pr.load_apifootball_by_date(picked_date.strftime("%Y-%m-%d"), af_key) if af_key else ([], "Add API-Football Key in Sidebar/Secrets.")
    else:
        if not okey: st.warning("Add The Odds API key in Sidebar/Secrets.")
        else: date_games = [e for e in odds_events if e["DateTime"].startswith(picked_date.strftime("%Y-%m-%d"))] or odds_events
    if d_err: st.warning(d_err)
    if odds_err: st.warning(odds_err)
    for g in date_games:
        if (not g["1"] or not g["X"] or not g["2"]) and odds_dict:
            fd = pr.find_odds(g["Home"], g["Away"], odds_dict)
            if fd: g["1"], g["X"], g["2"], g["Bookie"] = fd
    if not date_games: st.info("No matches found for this date.")
    else:
        fc1, fc2 = st.columns([2.2, 1])
        f_lgs = fc1.multiselect("Filter Leagues", sorted({g["League"] for g in date_games}), key="dt_flg")
        hide_fin = fc2.checkbox("Hide Finished Games", value=True, key="dt_hfin")
        filtered = [g for g in date_games if (not f_lgs or g["League"] in f_lgs) and (not hide_fin or not g.get("IsFinished"))] or date_games
        ml = ["-- Pick a Match for Deep View --"] + [f"{g['League']} | {g['Home']} vs {g['Away']}" for g in filtered]
        saved_cm = prefs.get("dt_cm", ml[0])
        cm = st.selectbox("🎯 Inspect Match", ml, index=ml.index(saved_cm) if saved_cm in ml else 0)
        if cm != prefs.get("dt_cm"):
            prefs["dt_cm"] = cm; pr.save_state("prefs", prefs)
        if cm != ml[0]:
            g = filtered[ml.index(cm)-1]
            df_mh = pr.load_goal_fixtures(g["LeagueId"], gkey)[0] if (g.get("LeagueId") and gkey) else pr._match_builtin_df(g.get("League", ""))
            o1a, oxa, o2a = float(g["1"] or 1.90), float(g["X"] or 3.40), float(g["2"] or 3.90)
            rd = pr.analyze_fixture(df_mh, g["Home"], g["Away"], o1a, oxa, o2a); rwd = rd["_raw"]
            news = _safe_news(g["Home"], g["Away"], g["League"], g.get("EventId",""), g.get("FixtureId",""), af_key)
            pr.save_state("last_match", {"home":g["Home"],"away":g["Away"],"lg":g["League"],"o1":o1a,"ox":oxa,"o2":o2a,"lid":g.get("LeagueId"),"eid":g.get("EventId",""),"fid":g.get("FixtureId","")})
            hp, ap = rwd.get("h_pos", "Pos: N/A"), rwd.get("a_pos", "Pos: N/A")
            if hp != "Pos: N/A" and ap != "Pos: N/A":
                st.markdown(f'<div class="glass-card"><b>🏆 League Standings:</b> <b>{g["Home"]}</b> <span class="p-green"><b>{hp}</b></span> &nbsp;vs&nbsp; <b>{g["Away"]}</b> <span class="p-blue"><b>{ap}</b></span></div>', unsafe_allow_html=True)
            _show_news_box(news)
            m1,m2,m3,m4,m5 = st.columns(5)
            m1.metric("Recommended Pick", f"{rd['Tip']} ({rd['Prob']}%)")
            m2.metric("Confidence", rd["Tier"])
            m3.metric("1st-Half Goals", rd["1H Ov 0.5"])
            m4.metric("Corners Rating", rd["Corners"])
            m5.metric("Bookie Odds", f"{o1a} / {oxa} / {o2a}")
            st.markdown(f'<div class="glass-card"><b>🧠 Breakdown:</b> <b>{rwd["verdict"]}</b><br><b>⚠️ Risks:</b> <span style="color:#fca5a5;"><b>{rd["Risks"]}</b></span></div>', unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            if b1.button("🎟️ Add to Ticket Pool", key="d_add", use_container_width=True):
                rc = {k:v for k,v in rd.items() if k!="_raw"}; rc["Competition"], rc["_mkts"] = g["League"], rwd["mkts"]
                st.session_state.daily_list.append(rc); pr.save_state("daily_list", st.session_state.daily_list[:40]); st.success("Added to Ticket Generator!")
            pod = {"1":o1a,"X":oxa,"2":o2a,"1X":round(1/(1/o1a+1/oxa),2),"X2":round(1/(1/o2a+1/oxa),2)}.get(rd["Tip"], o1a)
            if b2.button("💾 Record to Tracker", key="d_save", use_container_width=True):
                pr.save_bet(g["League"], rd["Match"], rd["Tip"], rd["Conf"], pod, float(prefs.get("stake", 1000.0)), rd["Market"], float(rd["Prob"]), str(g.get("DateWAT",""))); st.success("Recorded!")
        view_games = filtered[:35]
        st.caption(f"Showing **{len(view_games)}** of **{len(filtered)}** matches · Last updated: {wat_now}")
        with st.spinner("Generating predictions..."): pred_rows = pr.enrich_date_games(view_games, gkey, odds_dict, 25)
        st.markdown(sh.render_analysis_cards(pred_rows), unsafe_allow_html=True)

elif active_tab == "🔍 League":
    if load_err: st.error(load_err)
    ht = (set(df_league["HomeTeam"].unique()) | set(df_league["AwayTeam"].unique())) if not df_league.empty else set()
    teams = sorted(ht | {t for item in upcoming_fixtures for t in (item[1], item[2])})
    if not teams: st.info("Pick a league or cup in the left sidebar.")
    else:
        st.caption(f"**{selected_comp}** · Finished: **{len(df_league)}** · Upcoming: **{len(upcoming_fixtures)}**")
        dh = teams.index(prefs["home_t"]) if prefs.get("home_t") in teams else 0
        da = teams.index(prefs["away_t"]) if prefs.get("away_t") in teams else min(1, len(teams)-1)
        if upcoming_fixtures:
            lbs = ["-- Manual / Saved --"] + [f"{x[0]} | {x[1]} vs {x[2]}" for x in upcoming_fixtures]
            pk = st.selectbox("📅 Pick Upcoming Match for Deep Inspection", lbs)
            if pk != lbs[0]:
                _, fh, fa, *_ = upcoming_fixtures[lbs.index(pk)-1]
                if fh in teams and fa in teams: dh, da = teams.index(fh), teams.index(fa)
        c1, c2 = st.columns(2)
        home_t = c1.selectbox("Home Team", teams, index=dh); away_t = c2.selectbox("Away Team", teams, index=da)
        ao = pr.find_odds(home_t, away_t, odds_dict)
        do1, dox, do2 = (ao[0], ao[1], ao[2]) if ao else (float(prefs.get("o1",1.85)), float(prefs.get("ox",3.50)), float(prefs.get("o2",4.20)))
        oc1, oc2, oc3, oc4 = st.columns([1,1,1,1.3])
        o1 = oc1.number_input("Odds 1", 1.01, value=float(do1), step=0.05); ox = oc2.number_input("Odds X", 1.01, value=float(dox), step=0.05); o2 = oc3.number_input("Odds 2", 1.01, value=float(do2), step=0.05)
        stake = oc4.number_input("Stake (₦)", 1.0, value=float(prefs.get("stake",1000.0)), step=100.0)
        nprefs = {**prefs, "mode":mode,"comp":selected_comp,"home_t":home_t,"away_t":away_t,"o1":o1,"ox":ox,"o2":o2,"stake":stake,"ai_prov":ai_prov,"gkey":gkey,"okey":okey,"af_key":af_key}
        if mode == modes[2]: nprefs["sq"] = sq
        if nprefs != prefs: pr.save_state("prefs", nprefs)
        if home_t != away_t:
            res = pr.analyze_fixture(df_league, home_t, away_t, o1, ox, o2); raw = res["_raw"]
            news = _safe_news(home_t, away_t, selected_comp, "", "", af_key)
            pr.save_state("last_match", {"home":home_t,"away":away_t,"lg":selected_comp,"o1":o1,"ox":ox,"o2":o2,"mode":mode,"comp":selected_comp})
            hp, ap = raw.get("h_pos", "Pos: N/A"), raw.get("a_pos", "Pos: N/A")
            if hp != "Pos: N/A" and ap != "Pos: N/A":
                st.markdown(f'<div class="glass-card"><b>🏆 League Position:</b> <b>{home_t}</b> <span class="p-green"><b>{hp}</b></span> &nbsp;vs&nbsp; <b>{away_t}</b> <span class="p-blue"><b>{ap}</b></span></div>', unsafe_allow_html=True)
            _show_news_box(news)
            m1,m2,m3,m4,m5 = st.columns(5)
            m1.metric("Best Selection", f"{res['Tip']} ({res['Prob']}%)")
            m2.metric("Confidence", res["Tier"])
            m3.metric("1st-Half Goals", res["1H Ov 0.5"])
            m4.metric("Corners Rating", res["Corners"])
            m5.metric("Exact Score", res["Score"])
            st.markdown(f'<div class="glass-card"><b>🧠 Analysis:</b> <b>{raw["verdict"]}</b><br><b>⚠️ Risks:</b> <span style="color:#fca5a5;"><b>{res["Risks"]}</b></span> | <b>Top Scores:</b> <b>{", ".join(raw["top_scores"])}</b></div>', unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            if b1.button("🎟️ Add to Ticket Pool", use_container_width=True):
                rc = {k:v for k,v in res.items() if k!="_raw"}; rc["Competition"], rc["_mkts"] = selected_comp, raw["mkts"]
                st.session_state.daily_list.append(rc); pr.save_state("daily_list", st.session_state.daily_list[:40]); st.success("Added!")
            podds = {"1":o1,"X":ox,"2":o2,"1X":round(1/(1/o1+1/ox),2),"X2":round(1/(1/o2+1/ox),2)}.get(res["Tip"], o1)
            if b2.button("💾 Record to Tracker", use_container_width=True):
                pr.save_bet(selected_comp, res["Match"], res["Tip"], res["Conf"], podds, stake, res["Market"], float(res["Prob"])); st.success("Recorded!")
            ch, ca = st.columns(2); h5, a5, h10, a10 = raw["h5"], raw["a5"], raw["h10"], raw["a10"]
            hb, ab = (f" [{hp}]" if hp != "Pos: N/A" else ""), (f" [{ap}]" if ap != "Pos: N/A" else "")
            ch.info(f"🏠 **{home_t}{hb}:** L5 `{h5['form']}` | L10 Goals `{h10['gf']}/{h10['ga']}` | Power `{h5['power']}` | Corners `{h10['c_for']}`")
            ca.info(f"✈️ **{away_t}{ab}:** L5 `{a5['form']}` | L10 Goals `{a10['gf']}/{a10['ga']}` | Power `{a5['power']}` | Corners `{a10['c_for']}`")
            with st.expander("📊 All Real-Data Markets (Probabilities)"):
                st.write(" · ".join([f"**{k}:** `{v*100:.1f}%`" for k, v in raw["mkts"].items()]))
        bt_rows = pr.backtest_league_markets(df_league)
        if bt_rows:
            with st.expander("📈 League Market Accuracy Report (Last 40 Finished Games)"):
                for b in bt_rows: st.write(f"**{b['Market']}:** **{b['Accuracy']}%** ({b['Won']}/{b['Tested']} Won)")
        if upcoming_fixtures:
            st.divider(); st.subheader("📋 Upcoming Analyzed Fixtures")
            rows = []
            for dt, fh, fa, eo1, eox, eo2, _ in upcoming_fixtures:
                fo = pr.find_odds(fh, fa, odds_dict); has_o = bool(fo or eo1)
                u1, ux, u2 = (fo[0], fo[1], fo[2]) if fo else (eo1 or 1.85, eox or 3.50, eo2 or 4.20)
                a = pr.analyze_fixture(df_league, fh, fa, u1, ux, u2)
                rows.append({"Date":dt,"Match":a["Match"],"1/X/2":f"{u1}/{ux}/{u2}" if has_o else "-","Tip":a["Tip"],"Prob":a["Prob"],"Tier":a["Tier"],"Safest":a["Safest"],"O/U 2.5":a["O/U 2.5"],"BTTS":a["BTTS"],"1H Ov 0.5":a["1H Ov 0.5"],"Corners":a["Corners"],"Risks":a["Risks"]})
            st.markdown(sh.render_analysis_cards(rows), unsafe_allow_html=True)

elif active_tab == "🤖 AI Commander":
    amodes = ["📅 Daily 1,000+ Leagues (GOAL API)", "🌍 Top Leagues (ESPN)", "⚡ API-Football Today", "🎯 Active Match Chat"]
    sa = prefs.get("ai_mode", amodes[0])
    ai_mode = st.radio("AI Mode", amodes, index=amodes.index(sa) if sa in amodes else 0, horizontal=True)
    if ai_mode != prefs.get("ai_mode"): prefs["ai_mode"] = ai_mode; pr.save_state("prefs", prefs)

    if not ai_mode.startswith("🎯"):
        cmd_dt = st.date_input("Date (WAT)", value=pr.get_wat_now().date(), key="cmd_dt")
        if ai_mode.startswith("📅") and gkey:
            raw_d, _ = pr.load_goal_by_date(cmd_dt.strftime("%Y-%m-%d"), gkey)
            av_lgs = sorted({g["League"] for g in raw_d if not g.get("IsFinished")})
            picked_dlgs = st.multiselect("Filter Competitions (blank = scan top 25)", av_lgs, key="cmd_dlgs")
        elif ai_mode.startswith("🌍"):
            picked_lgs = st.multiselect("Choose Leagues", list(pr.SCAN_LEAGUES.keys()), default=["🇬🇧 Premier League","🇪🇸 La Liga","🏆 UEFA Champions League","🟠 UEFA Europa League"])
        
        cc1 = st.columns(4); cc2 = st.columns(4); cc3 = st.columns(4); qcmd = None
        if cc1[0].button("🌍 **SCAN ALL TODAY**", use_container_width=True): qcmd = "SCAN ALL GAMES TODAY"
        if cc1[1].button("🎯 **10 Safest**", use_container_width=True): qcmd = "Give me the 10 safest predictions for today's matches."
        if cc1[2].button("⚽ **20 Over 1.5**", use_container_width=True): qcmd = "Find 20 matches for Over 1.5 goals."
        if cc1[3].button("🔥 **Over 2.5**", use_container_width=True): qcmd = "Give me today's Over 2.5 goals games."
        if cc2[0].button("⏱️ **1H Goals (0.5)**", use_container_width=True): qcmd = "Find matches likely to have a goal in the first half."
        if cc2[1].button("🚩 **1H Corners (3.5)**", use_container_width=True): qcmd = "Give me 1H Over 3.5 corner predictions today."
        if cc2[2].button("🚩 **Corners 8.5**", use_container_width=True): qcmd = "Find games for Over 8.5 corners."
        if cc2[3].button("💎 **BTTS (GG)**", use_container_width=True): qcmd = "Give me BTTS predictions."
        if cc3[0].button("🏆 **10 Straight Wins**", use_container_width=True): qcmd = "Give me 10 straight wins today."
        if cc3[1].button("⚖️ **Compare O1.5/O2.5**", use_container_width=True): qcmd = "Compare Over 1.5 and Over 2.5 for today's matches."
        if cc3[2].button("🎟️ **5-Game Acca**", use_container_width=True): qcmd = "Give me a 5-game accumulator."
        if cc3[3].button("🎲 **10 Risky**", use_container_width=True): qcmd = "Generate 10 risky selections with attractive odds."

        with st.form("ai_cmd_form", clear_on_submit=False):
            tcmd = st.text_input("Ask Your AI Football Analyst Anything:", placeholder="e.g. Find 20 matches for Over 1.5 goals tomorrow")
            csub = st.form_submit_button("Execute AI Research 🚀")
        cmd_txt = qcmd if qcmd else (tcmd.strip() if csub and tcmd.strip() else None)
        if cmd_txt:
            with st.spinner("Scanning worldwide fixtures & evaluating markets..."):
                cl = cmd_txt.lower()
                if "tomorrow" in cl or "yesterday" in cl or any(f"202" in cl for _ in [1] if "-" in cl):
                    gms, rep, _ = pr.run_autonomous_nl_query(ai_prov, ai_key, cmd_txt, gkey, odds_dict, af_key, None)
                else:
                    if ai_mode.startswith("📅"): gms, err = pr.scan_goal_date_games(cmd_dt.strftime("%Y-%m-%d"), gkey, odds_dict, picked_dlgs or None, True, 25) if gkey else ([], "Add GOAL API Key in Sidebar.")
                    elif ai_mode.startswith("🌍"): gms, err = pr.scan_selected_leagues(picked_lgs, odds_dict), ""
                    else: gms, err = pr.scan_apifootball_date_games(cmd_dt.strftime("%Y-%m-%d"), af_key, odds_dict) if af_key else ([], "Add API-Football Key in Sidebar.")
                    if err: st.error(err)
                    rep = pr.command_ai_multi(ai_prov, ai_key, gms, cmd_txt)
                st.session_state.cmd_games = gms
                st.session_state.cmd_result = rep
                pr.save_state("cmd_games", gms[:50])
                pr.save_state("cmd_result", rep)
        
        if st.session_state.cmd_result: st.markdown(f'<div class="glass-card">{st.session_state.cmd_result}</div>', unsafe_allow_html=True)
        if st.session_state.cmd_games:
            cat_view = st.selectbox("Filter Scanned Cards by Market", [
                "All Reliable Picks", "High Confidence (75%+)", "⏱️ 1H Over 0.5 Goals", "🚩 1H Corners Over 3.5",
                "Over 1.5 Goals", "Over 2.5 Goals", "Corners Over 8.5", "Straight Wins", "Double Chance", "BTTS (GG)", "Risky (<60%)"
            ])
            gpool = st.session_state.cmd_games
            if cat_view == "High Confidence (75%+)": view_l = [g for g in gpool if g.get("Reliable") and g.get("SafeProb",0) >= 0.75]
            elif cat_view == "⏱️ 1H Over 0.5 Goals": view_l = sorted([g for g in gpool if g.get("Reliable") and "1H Over 0.5" in g.get("_mkts",{})], key=lambda x: x["_mkts"]["1H Over 0.5"], reverse=True)[:20]
            elif cat_view == "🚩 1H Corners Over 3.5": view_l = sorted([g for g in gpool if g.get("Reliable") and "1H Corners Over 3.5" in g.get("_mkts",{})], key=lambda x: x["_mkts"]["1H Corners Over 3.5"], reverse=True)[:20]
            elif cat_view == "Over 1.5 Goals": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: x["_mkts"].get("Over 1.5",0), reverse=True)[:20]
            elif cat_view == "Over 2.5 Goals": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: x["_mkts"].get("Over 2.5",0), reverse=True)[:20]
            elif cat_view == "Corners Over 8.5": view_l = sorted([g for g in gpool if "Corners Over 8.5" in g.get("_mkts",{})], key=lambda x: x["_mkts"]["Corners Over 8.5"], reverse=True)[:20]
            elif cat_view == "Straight Wins": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: max(x["_mkts"].get("Home Win (1)",0), x["_mkts"].get("Away Win (2)",0)), reverse=True)[:20]
            elif cat_view == "Double Chance": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: max(x["_mkts"].get("1X",0), x["_mkts"].get("X2",0)), reverse=True)[:20]
            elif cat_view == "BTTS (GG)": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: x["_mkts"].get("BTTS Yes",0), reverse=True)[:20]
            elif cat_view == "Risky (<60%)": view_l = [g for g in gpool if g.get("Reliable") and g.get("Prob",70) < 60][:20]
            else: view_l = [g for g in gpool if g.get("Reliable")][:25] or gpool[:20]
            st.markdown(sh.render_analysis_cards(view_l), unsafe_allow_html=True)
    else:
        lm = pr.load_state("last_match", None)
        if not lm: st.info("Select a match in **By Date** or **League** first.")
        else:
            df_lm = pr.load_goal_fixtures(lm["lid"], gkey)[0] if (lm.get("lid") and gkey) else (df_league if not df_league.empty else pr._match_builtin_df(lm["lg"]))
            res_lm = pr.analyze_fixture(df_lm, lm["home"], lm["away"], lm["o1"], lm["ox"], lm["o2"])
            news_lm = _safe_news(lm["home"], lm["away"], lm["lg"], lm.get("eid",""), lm.get("fid",""), af_key)
            st.success(f"**Active:** **{res_lm['Match']}** ({lm['lg']}) | Recommended: **{res_lm['Tip']}** ({res_lm['Prob']}%)")
            ctx = pr.build_ctx(res_lm, pr.get_h2h(df_lm, lm["home"], lm["away"]), lm["lg"], news_lm)
            with st.form("ai_form", clear_on_submit=True):
                tq = st.text_input("Ask AI Analyst:", placeholder="Ask about 1H goals, corners, risks, or odds...")
                sub = st.form_submit_button("Ask AI 🚀")
            if sub and tq.strip():
                st.session_state.ai_messages.append({"role":"user","content":tq.strip()})
                with st.spinner("Analyzing..."):
                    sys_p = f"You are a professional football betting analyst. Use ONLY these stats:\n{ctx}"
                    rep = pr.smart_advisor(res_lm, tq.strip()) if (ai_prov==ai_provs[0] or not ai_key.strip()) else pr.ask_llm(ai_prov, ai_key, sys_p, st.session_state.ai_messages[:-1], tq.strip())
                st.session_state.ai_messages.append({"role":"assistant","content":rep}); pr.save_state("ai_messages", st.session_state.ai_messages[-20:])
            for m in reversed(st.session_state.ai_messages):
                with st.chat_message(m["role"]): st.markdown(m["content"])
            if st.session_state.ai_messages and st.button("🧹 Clear Chat"): st.session_state.ai_messages = []; pr.save_state("ai_messages", []); st.rerun()

elif active_tab == "🎟️ Ticket Generator":
    ut.render_ticket_tab(prefs, gkey, af_key, odds_dict)
    if st.session_state.daily_list: pr.save_state("daily_list", st.session_state.daily_list[:40])
    if st.session_state.cmd_games: pr.save_state("cmd_games", st.session_state.cmd_games[:40])

else:
    ut.render_tracker_tab(gkey, af_key)
