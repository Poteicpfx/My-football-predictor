import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import predictor as pr
import sporty_helper as sh
import ui_tabs as ut

st.set_page_config(page_title="AI Football Analytics Pro", page_icon="⚽", layout="wide")
st.markdown(sh.NAVY_PRO_CSS, unsafe_allow_html=True)

pr.init_db()
prefs = pr.load_state("prefs", {})
if "daily_list" not in st.session_state: st.session_state.daily_list = pr.load_state("daily_list", [])
if "ai_messages" not in st.session_state: st.session_state.ai_messages = pr.load_state("ai_messages", [])
if "cmd_result" not in st.session_state: st.session_state.cmd_result = pr.load_state("cmd_result", "")
if "cmd_games" not in st.session_state: st.session_state.cmd_games = pr.load_state("cmd_games", [])
if "ai_show_n" not in st.session_state: st.session_state.ai_show_n = 10

def _safe_news(h, a, lg="", eid="", fid="", afk=""):
    fn = getattr(pr, "load_team_news_and_lineup", None)
    return fn(h, a, lg, eid, fid, afk) if fn else {"headlines": [], "lineups": [], "injuries": []}

def _show_news(news):
    if news["injuries"] or news["lineups"] or news["headlines"]:
        pts = []
        if news["injuries"]: pts.append("<b>Injuries:</b> " + " · ".join(news["injuries"]))
        if news["lineups"]: pts.append("<b>Lineups:</b> " + " · ".join(news["lineups"]))
        if news["headlines"]: pts.append("<b>News:</b> " + " · ".join(news["headlines"]))
        st.markdown('<div class="glass-card">' + "<br>".join(pts) + '</div>', unsafe_allow_html=True)

def _date_picker(kp):
    c1, c2 = st.columns([1.4, 1])
    opt = c1.radio("Date", ["Today", "Tomorrow", "Custom"], horizontal=True, key=f"{kp}_dq", label_visibility="collapsed")
    nw = pr.get_wat_now().date()
    if opt == "Today": return nw
    if opt == "Tomorrow": return nw + timedelta(days=1)
    return c2.date_input("Pick Date", value=nw, key=f"{kp}_dc", label_visibility="collapsed")

def _comp_picker(avail_lgs, kp):
    if not avail_lgs: return []
    mk = f"{kp}_ms"
    if mk not in st.session_state: st.session_state[mk] = []
    c1, c2, c3 = st.columns([2, 0.85, 0.85])
    q = c1.text_input("Search", placeholder="Search competitions...", key=f"{kp}_q", label_visibility="collapsed")
    vis = [x for x in avail_lgs if q.lower().strip() in x.lower()] if q.strip() else avail_lgs
    if c2.button("Select All", key=f"{kp}_all", use_container_width=True): st.session_state[mk] = list(vis)
    if c3.button("Clear All", key=f"{kp}_clr", use_container_width=True): st.session_state[mk] = []
    st.session_state[mk] = [x for x in st.session_state[mk] if x in vis]
    return st.multiselect(f"Competitions ({len(st.session_state[mk])}/{len(avail_lgs)} selected)", vis, key=mk)

# --- SIDEBAR SETTINGS ---
st.sidebar.header("Data & AI Keys")
gkey = st.sidebar.text_input("GOAL API Key", value=pr.get_secret("GOAL_API_KEY", prefs.get("gkey", "")), type="password")
okey = st.sidebar.text_input("The Odds API Key", value=pr.get_secret("ODDS_API_KEY", prefs.get("okey", "")), type="password")
af_key = st.sidebar.text_input("API-Football Key (Optional)", value=pr.get_secret("API_FOOTBALL_KEY", prefs.get("af_key", "")), type="password")

st.sidebar.divider()
st.sidebar.header("League Explorer Source")
modes = ["UEFA, CAF, AFC & FIFA Cups", "30 Global Leagues", "All 1,000+ Leagues (GOAL API)"]
sm = prefs.get("mode", modes[0])
mode = st.sidebar.radio("Source", modes, index=modes.index(sm) if sm in modes else 0)
df_league, upcoming_fixtures, selected_comp, load_err = pd.DataFrame(), [], "", ""
if mode == modes[0]:
    ks = list(pr.ESPN_CUPS.keys()); sc = prefs.get("comp", ks[0])
    selected_comp = st.sidebar.selectbox("Tournament", ks, index=ks.index(sc) if sc in ks else 0)
    df_league, upcoming_fixtures, load_err = pr.load_espn(pr.ESPN_CUPS[selected_comp])
elif mode == modes[1]:
    all_l = {**pr.MAIN_LEAGUES, **pr.WORLD_LEAGUES}; ks = list(all_l.keys()); sc = prefs.get("comp", ks[0])
    selected_comp = st.sidebar.selectbox("League", ks, index=ks.index(sc) if sc in ks else 0)
    code = all_l[selected_comp]
    df_league, upcoming_fixtures, load_err = pr.load_main_csv(code) if selected_comp in pr.MAIN_LEAGUES else pr.load_world_csv(code)
else:
    sq = st.sidebar.text_input("Search Competition", value=prefs.get("sq", "Premier League"))
    if gkey and sq:
        found = pr.search_goal_leagues(sq, gkey)
        if found:
            opts = {f"{x.get('name')} ({(x.get('country') or {}).get('name', 'Intl')})": x.get("id") for x in found}
            oks = list(opts.keys()); sc = prefs.get("comp", oks[0])
            selected_comp = st.sidebar.selectbox("Pick Competition", oks, index=oks.index(sc) if sc in oks else 0)
            df_league, upcoming_fixtures, load_err = pr.load_goal_fixtures(opts[selected_comp], gkey)
        else: st.sidebar.warning("No competition matched.")
    else: st.sidebar.info("Add GOAL API Key above.")

st.sidebar.divider()
st.sidebar.header("AI Analyst Engine")
ai_provs = ["Built-in Smart Advisor (No Key)", "Groq (Free AI)", "Google Gemini (Free AI)"]
sp = prefs.get("ai_prov", ai_provs[0])
ai_prov = st.sidebar.selectbox("Engine", ai_provs, index=ai_provs.index(sp) if sp in ai_provs else 0)
sec_ai = pr.get_secret("GROQ_API_KEY") if ai_prov == "Groq (Free AI)" else (pr.get_secret("GEMINI_API_KEY") if ai_prov == "Google Gemini (Free AI)" else "")
ai_key = st.sidebar.text_input("Free AI Key", value=sec_ai, type="password") if ai_prov != ai_provs[0] else ""
odds_events, odds_dict, odds_err = pr.load_the_odds_api(okey)

# --- COMPACT HEADER & NAVIGATION ---
wat_now = pr.get_wat_now().strftime("%d %b · %H:%M WAT")
last_sync = pr.load_state("last_sync", "Not synced yet")
sync_cls = "status-pill" if last_sync != "Not synced yet" else "status-pill status-warn"
st.markdown(f'<div class="top-bar"><div><div class="brand-t">⚽ AI Football Analytics Pro</div><div class="brand-s">{wat_now} · Last Update: {last_sync}</div></div><span class="{sync_cls}">● Data: {"Connected" if (gkey or af_key or not odds_err) else "ESPN Only"}</span></div>', unsafe_allow_html=True)

TABS = ["AI Commander", "Fixtures", "League", "Ticket Generator", "Tracker"]
url_tab = st.query_params.get("tab", "")
def_tab = url_tab if url_tab in TABS else prefs.get("active_tab", "AI Commander")
if def_tab not in TABS: def_tab = "AI Commander"
active_tab = st.radio("Nav", TABS, index=TABS.index(def_tab), horizontal=True, label_visibility="collapsed", key="nav_radio")
if active_tab != prefs.get("active_tab") or url_tab != active_tab:
    prefs["active_tab"] = active_tab; st.query_params["tab"] = active_tab; pr.save_state("prefs", prefs)

if active_tab == "AI Commander":
    amodes = ["GOAL API (1,000+ Leagues)", "ESPN (Top Leagues)", "API-Football", "Active Match Chat"]
    sa = prefs.get("ai_mode", amodes[0])
    ai_mode = st.radio("Data Source", amodes, index=amodes.index(sa) if sa in amodes else 0, horizontal=True)
    if ai_mode != prefs.get("ai_mode"): prefs["ai_mode"] = ai_mode; pr.save_state("prefs", prefs)

    if ai_mode != "Active Match Chat":
        src_ok = True if (ai_mode.startswith("ESPN") or (ai_mode.startswith("GOAL") and gkey) or (ai_mode.startswith("API") and af_key)) else False
        st.caption(f"Source: **{ai_mode}** · Status: **{'Ready' if src_ok else 'API Key Required'}** · Last Update: **{last_sync}**")
        cmd_dt = _date_picker("ai")
        picked_dlgs, picked_lgs = [], []
        if ai_mode.startswith("GOAL"):
            if not gkey: st.warning("Add your GOAL API key in the sidebar (or Secrets) to scan all 1,000+ leagues.")
            else:
                raw_d, derr = pr.load_goal_by_date(cmd_dt.strftime("%Y-%m-%d"), gkey)
                if derr: st.error(derr)
                else: pr.save_state("last_sync", pr.get_wat_now().strftime("%H:%M WAT"))
                av_lgs = sorted({g["League"] for g in raw_d if not g.get("IsFinished")})
                picked_dlgs = _comp_picker(av_lgs, "ai_g")
        elif ai_mode.startswith("ESPN"):
            picked_lgs = _comp_picker(list(pr.SCAN_LEAGUES.keys()), "ai_e") or list(pr.SCAN_LEAGUES.keys())[:8]

        with st.form("ai_cmd_form", clear_on_submit=False):
            tcmd = st.text_area("Ask AI Commander (Natural Language):", placeholder="e.g. Find 20 matches for Over 1.5 goals, Give me Over 8.5 corners, or Scan all games today...", height=68)
            fc1, fc2 = st.columns([2, 1])
            csub = fc1.form_submit_button("Run AI Analysis", use_container_width=True)
            scan_all_btn = fc2.form_submit_button("Scan All Fixtures", use_container_width=True)

        qc1, qc2, qc3 = st.columns(3); qcmd = None
        if qc1.button("Over 1.5", use_container_width=True): qcmd = "Find 20 matches for Over 1.5 goals."
        if qc2.button("Over 2.5", use_container_width=True): qcmd = "Give me today's Over 2.5 goals games."
        if qc3.button("Over Corners", use_container_width=True): qcmd = "Find games for Over 8.5 corners."
        qc4, qc5, qc6 = st.columns(3)
        if qc4.button("BTTS (GG)", use_container_width=True): qcmd = "Give me BTTS predictions."
        if qc5.button("Straight Wins", use_container_width=True): qcmd = "Show me today's strongest straight-win predictions."
        if qc6.button("1H Over 0.5", use_container_width=True): qcmd = "Find matches likely to have a goal in the first half."

        cmd_txt = "SCAN ALL GAMES TODAY" if scan_all_btn else (qcmd if qcmd else (tcmd.strip() if csub and tcmd.strip() else None))
        if cmd_txt:
            prog = st.progress(15, text="Retrieving scheduled fixtures (WAT)...")
            cl = cmd_txt.lower()
            if "tomorrow" in cl or "yesterday" in cl:
                gms, rep, _ = pr.run_autonomous_nl_query(ai_prov, ai_key, cmd_txt, gkey, odds_dict, af_key, None)
                err = ""
            else:
                if ai_mode.startswith("GOAL"): gms, err = pr.scan_goal_date_games(cmd_dt.strftime("%Y-%m-%d"), gkey, odds_dict, picked_dlgs or None, True, 25) if gkey else ([], "GOAL API key missing.")
                elif ai_mode.startswith("ESPN"): gms, err = pr.scan_selected_leagues(picked_lgs, odds_dict), ""
                else: gms, err = pr.scan_apifootball_date_games(cmd_dt.strftime("%Y-%m-%d"), af_key, odds_dict) if af_key else ([], "API-Football key missing.")
                prog.progress(70, text=f"Analysed {len(gms)} fixtures. Evaluating markets...")
                rep = pr.command_ai_multi(ai_prov, ai_key, gms, cmd_txt) if not err else err
            prog.progress(100, text="Analysis complete"); prog.empty()
            if not err and gms: pr.save_state("last_sync", pr.get_wat_now().strftime("%H:%M WAT"))
            st.session_state.cmd_games = gms; st.session_state.cmd_result = rep; st.session_state.ai_show_n = 10
            pr.save_state("cmd_games", gms[:60]); pr.save_state("cmd_result", rep)

        gpool = st.session_state.cmd_games
        if gpool:
            rel_g = [g for g in gpool if g.get("Reliable")]
            m1, m2, m3 = st.columns(3)
            m1.metric("Fixtures Analysed", len(gpool))
            m2.metric("Qualifying Picks", len(rel_g))
            m3.metric("Showing Cards", min(st.session_state.ai_show_n, len(rel_g) or len(gpool)))
        if st.session_state.cmd_result:
            st.markdown(f'<div class="glass-card">{st.session_state.cmd_result}</div>', unsafe_allow_html=True)
        if gpool:
            cat = st.selectbox("Filter Prediction Cards", ["All Reliable Picks", "High Confidence (75%+)", "1H Over 0.5 Goals", "1H Corners Over 3.5", "Over 1.5 Goals", "Over 2.5 Goals", "Corners Over 8.5", "Straight Wins", "Double Chance", "BTTS (GG)"])
            n_lim = st.session_state.ai_show_n
            if cat == "High Confidence (75%+)": view_l = [g for g in gpool if g.get("Reliable") and g.get("SafeProb",0) >= 0.75][:n_lim]
            elif cat == "1H Over 0.5 Goals": view_l = sorted([g for g in gpool if g.get("Reliable") and "1H Over 0.5" in g.get("_mkts",{})], key=lambda x: x["_mkts"]["1H Over 0.5"], reverse=True)[:n_lim]
            elif cat == "1H Corners Over 3.5": view_l = sorted([g for g in gpool if g.get("Reliable") and "1H Corners Over 3.5" in g.get("_mkts",{})], key=lambda x: x["_mkts"]["1H Corners Over 3.5"], reverse=True)[:n_lim]
            elif cat == "Over 1.5 Goals": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: x["_mkts"].get("Over 1.5",0), reverse=True)[:n_lim]
            elif cat == "Over 2.5 Goals": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: x["_mkts"].get("Over 2.5",0), reverse=True)[:n_lim]
            elif cat == "Corners Over 8.5": view_l = sorted([g for g in gpool if "Corners Over 8.5" in g.get("_mkts",{})], key=lambda x: x["_mkts"]["Corners Over 8.5"], reverse=True)[:n_lim]
            elif cat == "Straight Wins": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: max(x["_mkts"].get("Home Win (1)",0), x["_mkts"].get("Away Win (2)",0)), reverse=True)[:n_lim]
            elif cat == "Double Chance": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: max(x["_mkts"].get("1X",0), x["_mkts"].get("X2",0)), reverse=True)[:n_lim]
            elif cat == "BTTS (GG)": view_l = sorted([g for g in gpool if g.get("Reliable")], key=lambda x: x["_mkts"].get("BTTS Yes",0), reverse=True)[:n_lim]
            else: view_l = [g for g in gpool if g.get("Reliable")][:n_lim] or gpool[:n_lim]
            st.markdown(sh.render_analysis_cards(view_l), unsafe_allow_html=True)
            if len(gpool) > n_lim and st.button("Load +10 More Matches", use_container_width=True):
                st.session_state.ai_show_n += 10; st.rerun()
    else:
        lm = pr.load_state("last_match", None)
        if not lm: st.info("Select a match in **Fixtures** or **League** first.")
        else:
            df_lm = pr.load_goal_fixtures(lm["lid"], gkey)[0] if (lm.get("lid") and gkey) else (df_league if not df_league.empty else pr._match_builtin_df(lm["lg"]))
            res_lm = pr.analyze_fixture(df_lm, lm["home"], lm["away"], lm["o1"], lm["ox"], lm["o2"])
            news_lm = _safe_news(lm["home"], lm["away"], lm["lg"], lm.get("eid",""), lm.get("fid",""), af_key)
            st.success(f"**Active Match:** {res_lm['Match']} ({lm['lg']}) · Tip: **{res_lm['Tip']}** ({res_lm['Prob']}%)")
            ctx = pr.build_ctx(res_lm, pr.get_h2h(df_lm, lm["home"], lm["away"]), lm["lg"], news_lm)
            with st.form("ai_form", clear_on_submit=True):
                tq = st.text_input("Ask AI Analyst:", placeholder="Ask about 1H goals, corners, risks, or odds...")
                sub = st.form_submit_button("Send")
            if sub and tq.strip():
                st.session_state.ai_messages.append({"role":"user","content":tq.strip()})
                with st.spinner("Analyzing..."):
                    sys_p = f"You are a professional football analyst. Use ONLY these stats:\n{ctx}"
                    rep = pr.smart_advisor(res_lm, tq.strip()) if (ai_prov==ai_provs[0] or not ai_key.strip()) else pr.ask_llm(ai_prov, ai_key, sys_p, st.session_state.ai_messages[:-1], tq.strip())
                st.session_state.ai_messages.append({"role":"assistant","content":rep}); pr.save_state("ai_messages", st.session_state.ai_messages[-20:])
            for m in reversed(st.session_state.ai_messages):
                with st.chat_message(m["role"]): st.markdown(m["content"])
            if st.session_state.ai_messages and st.button("Clear Chat"): st.session_state.ai_messages = []; pr.save_state("ai_messages", []); st.rerun()

elif active_tab == "Fixtures":
    picked_date = _date_picker("fx")
    fc1, fc2 = st.columns([2, 0.7])
    feeds = ["Major Games (ESPN Free)", "All 1,000+ Leagues (GOAL API)", "API-Football", "Live Bookie Card (The Odds API)"]
    sf = prefs.get("dt_feed", feeds[0])
    date_feed = fc1.selectbox("Source", feeds, index=feeds.index(sf) if sf in feeds else 0)
    if fc2.button("Refresh Data", use_container_width=True): st.cache_data.clear(); st.rerun()
    if date_feed != prefs.get("dt_feed"): prefs["dt_feed"] = date_feed; pr.save_state("prefs", prefs)

    date_games, d_err = [], ""
    if date_feed.startswith("Major"): date_games, d_err = pr.load_espn_by_date(picked_date.strftime("%Y%m%d"))
    elif date_feed.startswith("All"): date_games, d_err = pr.load_goal_by_date(picked_date.strftime("%Y-%m-%d"), gkey) if gkey else ([], "Add GOAL API Key in Sidebar.")
    elif date_feed.startswith("API-"): date_games, d_err = pr.load_apifootball_by_date(picked_date.strftime("%Y-%m-%d"), af_key) if af_key else ([], "Add API-Football Key in Sidebar.")
    else:
        if not okey: st.warning("Add The Odds API key in Sidebar.")
        else: date_games = [e for e in odds_events if e["DateTime"].startswith(picked_date.strftime("%Y-%m-%d"))] or odds_events
    if d_err: st.warning(d_err)
    elif date_games: pr.save_state("last_sync", pr.get_wat_now().strftime("%H:%M WAT"))
    for g in date_games:
        if (not g["1"] or not g["X"] or not g["2"]) and odds_dict:
            fd = pr.find_odds(g["Home"], g["Away"], odds_dict)
            if fd: g["1"], g["X"], g["2"], g["Bookie"] = fd
    if not date_games: st.info("No fixtures found for this date.")
    else:
        st_f = st.radio("Status", ["Upcoming", "Live", "Completed", "All"], horizontal=True, key="fx_st")
        f_lgs = _comp_picker(sorted({g["League"] for g in date_games}), "fx")
        filtered = [g for g in date_games if (not f_lgs or g["League"] in f_lgs) and (st_f == "All" or sh.match_state(g) == st_f)]
        if not filtered: st.info(f"No {st_f.lower()} matches match your filter.")
        else:
            ml = ["-- Inspect a Match --"] + [f"{g['League']} | {g['Home']} vs {g['Away']}" for g in filtered]
            cm = st.selectbox("Inspect Match Details", ml)
            if cm != ml[0]:
                g = filtered[ml.index(cm)-1]
                df_mh = pr.load_goal_fixtures(g["LeagueId"], gkey)[0] if (g.get("LeagueId") and gkey) else pr._match_builtin_df(g.get("League", ""))
                o1a, oxa, o2a = float(g["1"] or 1.90), float(g["X"] or 3.40), float(g["2"] or 3.90)
                rd = pr.analyze_fixture(df_mh, g["Home"], g["Away"], o1a, oxa, o2a); rwd = rd["_raw"]
                news = _safe_news(g["Home"], g["Away"], g["League"], g.get("EventId",""), g.get("FixtureId",""), af_key)
                pr.save_state("last_match", {"home":g["Home"],"away":g["Away"],"lg":g["League"],"o1":o1a,"ox":oxa,"o2":o2a,"lid":g.get("LeagueId"),"eid":g.get("EventId",""),"fid":g.get("FixtureId","")})
                if rwd["h_pos"] != "Pos: N/A":
                    st.markdown(f'<div class="glass-card"><b>Standings:</b> {g["Home"]} <span class="p-green">{rwd["h_pos"]}</span> vs {g["Away"]} <span class="p-blue">{rwd["a_pos"]}</span></div>', unsafe_allow_html=True)
                _show_news(news)
                m1,m2,m3,m4 = st.columns(4)
                m1.metric("Tip", f"{rd['Tip']} ({rd['Prob']}%)"); m2.metric("Confidence", rd["Tier"]); m3.metric("1H Ov 0.5", rd["1H Ov 0.5"]); m4.metric("Corners", rd["Corners"])
                st.markdown(f'<div class="glass-card"><b>Analysis:</b> {rwd["verdict"]}<br><b>Risks:</b> <span style="color:#FCA5A5;">{rd["Risks"]}</span></div>', unsafe_allow_html=True)
                b1, b2 = st.columns(2)
                if b1.button("Add to Ticket Pool", key="d_add", use_container_width=True):
                    rc = {k:v for k,v in rd.items() if k!="_raw"}; rc["Competition"], rc["_mkts"] = g["League"], rwd["mkts"]
                    st.session_state.daily_list.append(rc); pr.save_state("daily_list", st.session_state.daily_list[:40]); st.success("Added!")
                pod = {"1":o1a,"X":oxa,"2":o2a,"1X":round(1/(1/o1a+1/oxa),2),"X2":round(1/(1/o2a+1/oxa),2)}.get(rd["Tip"], o1a)
                if b2.button("Record to Tracker", key="d_save", use_container_width=True):
                    pr.save_bet(g["League"], rd["Match"], rd["Tip"], rd["Conf"], pod, float(prefs.get("stake", 1000.0)), rd["Market"], float(rd["Prob"]), str(g.get("DateWAT",""))); st.success("Recorded!")
            vg = filtered[:30]
            st.caption(f"Showing {len(vg)} of {len(filtered)} {st_f.lower()} fixtures (WAT)")
            with st.spinner("Loading predictions..."): pred_rows = pr.enrich_date_games(vg, gkey, odds_dict, 25)
            for g, r in zip(vg, pred_rows): r["LogoH"], r["LogoA"] = g.get("LogoH",""), g.get("LogoA","")
            st.markdown(sh.render_analysis_cards(pred_rows), unsafe_allow_html=True)

elif active_tab == "League":
    if load_err: st.error(load_err)
    ht = (set(df_league["HomeTeam"].unique()) | set(df_league["AwayTeam"].unique())) if not df_league.empty else set()
    teams = sorted(ht | {t for item in upcoming_fixtures for t in (item[1], item[2])})
    if not teams: st.info("Open the sidebar (top-left arrow) to choose a league or competition.")
    else:
        st.caption(f"**{selected_comp}** · Finished: **{len(df_league)}** · Upcoming: **{len(upcoming_fixtures)}**")
        dh = teams.index(prefs["home_t"]) if prefs.get("home_t") in teams else 0
        da = teams.index(prefs["away_t"]) if prefs.get("away_t") in teams else min(1, len(teams)-1)
        if upcoming_fixtures:
            lbs = ["-- Manual / Saved --"] + [f"{x[0]} | {x[1]} vs {x[2]}" for x in upcoming_fixtures]
            pk = st.selectbox("Pick Upcoming Match", lbs)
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
            if raw["h_pos"] != "Pos: N/A":
                st.markdown(f'<div class="glass-card"><b>Standings:</b> {home_t} <span class="p-green">{raw["h_pos"]}</span> vs {away_t} <span class="p-blue">{raw["a_pos"]}</span></div>', unsafe_allow_html=True)
            _show_news(news)
            m1,m2,m3,m4,m5 = st.columns(5)
            m1.metric("Tip", f"{res['Tip']} ({res['Prob']}%)"); m2.metric("Confidence", res["Tier"]); m3.metric("1H Ov 0.5", res["1H Ov 0.5"]); m4.metric("Corners", res["Corners"]); m5.metric("Score", res["Score"])
            st.markdown(f'<div class="glass-card"><b>Analysis:</b> {raw["verdict"]}<br><b>Risks:</b> <span style="color:#FCA5A5;">{res["Risks"]}</span> · <b>Top Scores:</b> {", ".join(raw["top_scores"])}</div>', unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            if b1.button("Add to Ticket Pool", use_container_width=True):
                rc = {k:v for k,v in res.items() if k!="_raw"}; rc["Competition"], rc["_mkts"] = selected_comp, raw["mkts"]
                st.session_state.daily_list.append(rc); pr.save_state("daily_list", st.session_state.daily_list[:40]); st.success("Added!")
            podds = {"1":o1,"X":ox,"2":o2,"1X":round(1/(1/o1+1/ox),2),"X2":round(1/(1/o2+1/ox),2)}.get(res["Tip"], o1)
            if b2.button("Record to Tracker", use_container_width=True):
                pr.save_bet(selected_comp, res["Match"], res["Tip"], res["Conf"], podds, stake, res["Market"], float(res["Prob"])); st.success("Recorded!")
            with st.expander("All Supported Market Probabilities"):
                st.write(" · ".join([f"**{k}:** `{v*100:.1f}%`" for k, v in raw["mkts"].items()]))
        bt_rows = pr.backtest_league_markets(df_league)
        if bt_rows:
            with st.expander("League Market Accuracy Report (Last 40 Games)"):
                for b in bt_rows: st.write(f"**{b['Market']}:** **{b['Accuracy']}%** ({b['Won']}/{b['Tested']})")
        if upcoming_fixtures:
            st.divider(); st.subheader("Upcoming Fixtures")
            rows = []
            for dt, fh, fa, eo1, eox, eo2, _ in upcoming_fixtures:
                fo = pr.find_odds(fh, fa, odds_dict); has_o = bool(fo or eo1)
                u1, ux, u2 = (fo[0], fo[1], fo[2]) if fo else (eo1 or 1.85, eox or 3.50, eo2 or 4.20)
                a = pr.analyze_fixture(df_league, fh, fa, u1, ux, u2)
                rows.append({"Date":dt,"Match":a["Match"],"1/X/2":f"{u1}/{ux}/{u2}" if has_o else "-","Tip":a["Tip"],"Prob":a["Prob"],"Tier":a["Tier"],"Safest":a["Safest"],"O/U 2.5":a["O/U 2.5"],"BTTS":a["BTTS"],"1H Ov 0.5":a["1H Ov 0.5"],"Corners":a["Corners"],"Risks":a["Risks"]})
            st.markdown(sh.render_analysis_cards(rows), unsafe_allow_html=True)

elif active_tab == "Ticket Generator":
    ut.render_ticket_tab(prefs, gkey, af_key, odds_dict)
    if st.session_state.daily_list: pr.save_state("daily_list", st.session_state.daily_list[:40])
    if st.session_state.cmd_games: pr.save_state("cmd_games", st.session_state.cmd_games[:40])

else:
    ut.render_tracker_tab(gkey, af_key)
