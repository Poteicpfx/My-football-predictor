import streamlit as st
from datetime import timedelta
import predictor as pr
import sporty_helper as sh

def _render_stat_rows(title, rows, key_col="Name"):
    if not rows:
        st.caption(f"{title}: No settled predictions yet.")
        return
    lines = [f"<div class='mmeta'><b>{title}</b></div>"]
    for r in rows:
        lines.append(f"<div class='mfoot'>{r[key_col]}: <b>{r['Win%']}%</b> ({r['Won']}/{r['Settled']}) · P/L: <b>₦{r['P/L']:+,.0f}</b></div>")
    st.markdown("<div class='glass-card'>" + "".join(lines) + "</div>", unsafe_allow_html=True)

def render_ticket_tab(prefs, gkey, af_key, odds_dict):
    st.subheader("Ticket Generator")
    with st.expander("Ticket Builder Controls", expanded=True):
        c1, c2, c3 = st.columns(3)
        n_opt = c1.selectbox("Selections", ["1", "3", "5", "10", "15", "Custom"], index=2, key="tg_nopt")
        n_gms = st.slider("Custom Count", 1, 20, 4, key="tg_ncust") if n_opt == "Custom" else int(n_opt)
        mkt_ch = c2.selectbox("Market", [
            "Best Mixed", "Match Result (1X2)", "Double Chance", "Draw No Bet",
            "Over 0.5 Goals", "Over 1.5 Goals", "Over 2.5 Goals", "Over 3.5 Goals",
            "Under 1.5 Goals", "Under 2.5 Goals", "Under 3.5 Goals", "BTTS (GG)",
            "1H Over 0.5", "1H Over 1.5", "2H Over 0.5",
            "Home Team Over 0.5", "Away Team Over 0.5",
            "1H Corners Over 3.5", "Corners Over 8.5", "Cards Over 3.5",
        ], key="tg_mkt")
        risk_lvl = c3.selectbox("Risk Level", ["Low (75%+)", "Medium (60%+)", "High (45-68%)", "Very High (<60% / Value)"], index=1, key="tg_risk")

        o1, o2, o3 = st.columns(3)
        min_o = o1.number_input("Min Leg Odd", 1.05, 10.0, 1.12, 0.05, key="tg_mino")
        max_o = o2.number_input("Max Leg Odd", 1.15, 25.0, 4.50, 0.25, key="tg_maxo")
        t_stk = o3.number_input("Stake (₦)", 50.0, 1000000.0, float(prefs.get("stake", 1000.0)), 100.0, key="tg_stk")

        s1, s2, s3 = st.columns([1.4, 1.0, 1.0])
        src_ch = s1.selectbox("Source", ["Use Current Scanned Games", "Top Leagues (ESPN Free)", "All 1,000+ Leagues (GOAL API)", "API-Football"], key="tg_src")
        dt_q = s2.selectbox("Date (WAT)", ["Today", "Tomorrow", "Custom"], key="tg_dtq")
        now_wat = pr.get_wat_now().date()
        dt_ch = now_wat if dt_q == "Today" else ((now_wat + timedelta(days=1)) if dt_q == "Tomorrow" else s3.date_input("Pick Date", value=now_wat, key="tg_dt"))

        if st.button("Generate AI Ticket", use_container_width=True, key="tg_go"):
            prog = st.progress(15, text="Fetching fixtures...")
            pool = st.session_state.get("cmd_games") or []
            if src_ch == "Top Leagues (ESPN Free)" or (src_ch == "Use Current Scanned Games" and not pool):
                prog.progress(55, text="Analyzing top leagues...")
                pool = pr.scan_selected_leagues(list(pr.SCAN_LEAGUES.keys())[:10], odds_dict)
            elif src_ch == "All 1,000+ Leagues (GOAL API)":
                prog.progress(50, text="Scanning GOAL API fixtures & history...")
                pool, gerr = pr.scan_goal_date_games(dt_ch.strftime("%Y-%m-%d"), gkey, odds_dict, None, True, 25) if gkey else ([], "Add GOAL API key in Sidebar.")
                if gerr: st.error(gerr)
            elif src_ch == "API-Football":
                prog.progress(50, text="Scanning API-Football fixtures...")
                pool, aerr = pr.scan_apifootball_date_games(dt_ch.strftime("%Y-%m-%d"), af_key, odds_dict) if af_key else ([], "Add API-Football key in Sidebar.")
                if aerr: st.error(aerr)
            prog.progress(100, text="Done")
            prog.empty()
            st.session_state.cmd_games = pool
            st.session_state.daily_list = pool

    pool = st.session_state.get("daily_list") or st.session_state.get("cmd_games") or []
    if not pool:
        st.info("Click **Generate AI Ticket** above or run a search in **AI Commander**.")
        return

    legs, toto, est_win, cprob, slip_txt, warn = sh.generate_advanced_ticket(pool, mkt_ch, int(n_gms), float(min_o), float(max_o), risk_lvl, float(t_stk))
    if warn:
        st.warning(warn)
        return

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Selections", len(legs))
    k2.metric("Combined Odds", toto)
    k3.metric("Combined Hit %", f"~{cprob}%")
    k4.metric("Est. Return", f"₦{est_win:,.0f}")
    st.caption("Probabilities are statistical estimates, not guarantees. Multi-match accumulators multiply variance.")

    st.markdown(sh.render_sporty_cards(legs), unsafe_allow_html=True)
    st.code(slip_txt, language=None)

    b1, b2, b3 = st.columns(3)
    if b1.button("Record Picks to Tracker", use_container_width=True, key="tg_save"):
        for l in legs:
            pr.save_bet(l["League"], l["Match"], l["Pick"], 7, l["Est. Odd"], round(t_stk / len(legs), 0), mkt_ch, float(l["ProbNum"]), str(l["Date"])[:10])
        st.success(f"Recorded {len(legs)} straight selections.")
    b2.link_button("Open SportyBet NG", "https://www.sportybet.com/ng/", use_container_width=True)
    if b3.button("Clear Pool", use_container_width=True, key="tg_clr"):
        st.session_state.daily_list = []; pr.save_state("daily_list", []); st.rerun()

def render_tracker_tab(gkey, af_key):
    st.subheader("Performance Dashboard & History")
    if st.button("Auto-Settle Pending Picks", use_container_width=True, key="tr_auto"):
        with st.spinner("Checking final scores..."):
            cnt = pr.auto_settle_pending_bets(gkey, af_key)
        st.success(f"Settled {cnt} finished predictions.") if cnt else st.info("No new finished scores matched pending bets yet.")

    bdf = pr.load_bets()
    if bdf.empty:
        st.info("No recorded predictions yet. Save selections before kickoff to track real accuracy.")
        return

    st_d = pr.compute_tracker_stats(bdf)
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Total", st_d["total"])
    k2.metric("Won / Lost", f"{st_d['won']} / {st_d['lost']}")
    k3.metric("Win Rate", f"{st_d['wr']}%")
    k4.metric("Net P/L", f"₦{st_d['profit']:+,.0f}")
    k5.metric("ROI", f"{st_d['roi']:+.1f}%")

    c1, c2 = st.columns(2)
    with c1: _render_stat_rows("Accuracy by Market", st_d["by_mkt"], "Name")
    with c2: _render_stat_rows("Accuracy by League", st_d["by_lg"][:8], "Name")
    c3, c4 = st.columns(2)
    with c3: _render_stat_rows("Weekly Performance", st_d["by_wk"][-6:], "Period")
    with c4: _render_stat_rows("Monthly Performance", st_d["by_mo"][-6:], "Period")

    st.divider(); st.markdown("**Locked Prediction History**")
    for _, row in bdf.head(40).iterrows():
        st.markdown(
            f"<div class='mcard'><div class='mmeta'><span>{row.get('league','')} · {row['date']}</span><span>{row['status']} ({row['profit']:+.0f})</span></div>"
            f"<div class='team-line'>{row['match_name']}</div>"
            f"<div class='prow'><span class='p-green'>{row.get('market','1X2')}: {row['tip']}</span><span class='p-blue'>Odd: {row['odds']}</span><span class='p-muted'>Stake: ₦{row['stake']:.0f}</span></div></div>",
            unsafe_allow_html=True,
        )
        if row["status"] == "Pending":
            bc1, bc2 = st.columns(2)
            if bc1.button("Mark Won", key=f"w_{row['id']}", use_container_width=True): pr.update_bet(row["id"], "Won"); st.rerun()
            if bc2.button("Mark Lost", key=f"l_{row['id']}", use_container_width=True): pr.update_bet(row["id"], "Lost"); st.rerun()
