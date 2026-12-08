import streamlit as st
import pandas as pd
from datetime import datetime
import predictor as pr
import sporty_helper as sh

def _render_stat_rows(title, rows, key_col="Name"):
    if not rows:
        st.caption(f"{title}: No settled predictions yet.")
        return
    lines = [f"<b>{title}</b>"]
    for r in rows:
        lines.append(f"<div class='mfoot'>{r[key_col]}: <b>{r['Win%']}%</b> ({r['Won']}/{r['Settled']}) · P/L: <b>₦{r['P/L']:+,.0f}</b></div>")
    st.markdown("<div class='mcard'>" + "".join(lines) + "</div>", unsafe_allow_html=True)

def render_ticket_tab(prefs, gkey, af_key, odds_dict):
    st.subheader("🎟️ AI Betting Ticket Generator")
    with st.expander("⚡ Ticket Controls & Filters", expanded=True):
        c1, c2, c3 = st.columns(3)
        n_opt = c1.selectbox("Games", ["1", "3", "5", "10", "15", "Custom"], index=2, key="tg_nopt")
        n_gms = st.slider("Custom Games", 1, 20, 4, key="tg_ncust") if n_opt == "Custom" else int(n_opt)
        mkt_ch = c2.selectbox("Market", [
            "Best Mixed", "Match Result (1X2)", "Double Chance", "Draw No Bet",
            "Over 1.5 Goals", "Over 2.5 Goals", "BTTS (GG)",
            "1H Over 0.5", "Corners Over 8.5", "Cards Over 3.5",
        ], key="tg_mkt")
        risk_lvl = c3.selectbox("Risk Level", [
            "Low (75%+)", "Medium (65%+)", "High (48-70%)", "Very High (<60% / Value)"
        ], index=1, key="tg_risk")

        o1, o2, o3 = st.columns(3)
        min_o = o1.number_input("Min Leg Odd", 1.05, 10.0, 1.12, 0.05, key="tg_mino")
        max_o = o2.number_input("Max Leg Odd", 1.15, 25.0, 4.50, 0.25, key="tg_maxo")
        t_stk = o3.number_input("Stake (₦)", 50.0, 1000000.0, float(prefs.get("stake", 1000.0)), 100.0, key="tg_stk")

        s1, s2 = st.columns([1.4, 1.6])
        src_ch = s1.selectbox("Fixture Pool", [
            "Use Current Scanned Games", "Scan Top Leagues (ESPN Free)",
            "Scan All 1,000+ Leagues Today (GOAL API)", "Scan API-Football Today"
        ], key="tg_src")
        dt_ch = s2.date_input("Scan Date (if scanning)", value=datetime.now().date(), key="tg_dt")

        if st.button("⚡ Generate AI Betting Ticket", use_container_width=True, key="tg_go"):
            with st.spinner("Scanning & filtering best statistical selections..."):
                pool = st.session_state.get("cmd_games") or []
                if src_ch == "Scan Top Leagues (ESPN Free)" or (src_ch == "Use Current Scanned Games" and not pool):
                    pool = pr.scan_selected_leagues(list(pr.SCAN_LEAGUES.keys())[:10], odds_dict)
                elif src_ch == "Scan All 1,000+ Leagues Today (GOAL API)":
                    pool, gerr = pr.scan_goal_date_games(dt_ch.strftime("%Y-%m-%d"), gkey, odds_dict, None, True, 20) if gkey else ([], "Add GOAL API key in Sidebar.")
                    if gerr: st.error(gerr)
                elif src_ch == "Scan API-Football Today":
                    pool, aerr = pr.scan_apifootball_date_games(dt_ch.strftime("%Y-%m-%d"), af_key, odds_dict) if af_key else ([], "Add API-Football key in Sidebar/Secrets.")
                    if aerr: st.error(aerr)
                st.session_state.cmd_games = pool
                st.session_state.daily_list = pool

    pool = st.session_state.get("daily_list") or st.session_state.get("cmd_games") or []
    if not pool:
        st.info("Click **⚡ Generate AI Betting Ticket** above to scan fixtures and build your ticket.")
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
    st.caption("⚠️ Probabilities are statistical estimates, not guarantees. Multi-match accumulators multiply risk even when individual picks have high confidence.")

    st.markdown(sh.render_sporty_cards(legs), unsafe_allow_html=True)
    st.markdown("**📋 Copy Complete Ticket:**")
    st.code(slip_txt, language=None)

    b1, b2, b3 = st.columns(3)
    if b1.button("💾 Record Straight Picks to Tracker", use_container_width=True, key="tg_save"):
        for l in legs:
            pr.save_bet(l["League"], l["Match"], l["Pick"], 7, l["Est. Odd"], round(t_stk / len(legs), 0), mkt_ch, float(l["ProbNum"]), str(l["Date"])[:10])
        st.success(f"Recorded {len(legs)} straight selections to Tracker!")
    b2.link_button("📲 Open SportyBet NG", "https://www.sportybet.com/ng/", use_container_width=True)
    if b3.button("🗑️ Clear Ticket Pool", use_container_width=True, key="tg_clr"):
        st.session_state.daily_list = []; pr.save_state("daily_list", []); st.rerun()

def render_tracker_tab(gkey, af_key):
    st.subheader("📒 Performance Dashboard & Prediction History")
    if st.button("🔄 Auto-Settle Pending Picks From Final Scores", use_container_width=True, key="tr_auto"):
        with st.spinner("Checking final scores..."):
            cnt = pr.auto_settle_pending_bets(gkey, af_key)
        st.success(f"Settled {cnt} finished predictions automatically!") if cnt else st.info("No matching finished scores found for pending bets yet.")

    bdf = pr.load_bets()
    if bdf.empty:
        st.info("No recorded predictions yet. Save picks from **By Date**, **League**, or **Ticket Generator** before kickoff.")
        return

    st_d = pr.compute_tracker_stats(bdf)
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Total", st_d["total"])
    k2.metric("Won / Lost", f"{st_d['won']} / {st_d['lost']}")
    k3.metric("Win Rate", f"{st_d['wr']}%")
    k4.metric("Net P/L", f"₦{st_d['profit']:+,.0f}")
    k5.metric("ROI", f"{st_d['roi']:+.1f}%")

    c1, c2 = st.columns(2)
    with c1: _render_stat_rows("Accuracy by Betting Market", st_d["by_mkt"], "Name")
    with c2: _render_stat_rows("Accuracy by League", st_d["by_lg"][:8], "Name")
    c3, c4 = st.columns(2)
    with c3: _render_stat_rows("Weekly Performance", st_d["by_wk"][-6:], "Period")
    with c4: _render_stat_rows("Monthly Performance", st_d["by_mo"][-6:], "Period")

    st.divider(); st.markdown("**Prediction History (Locked Pre-Match)**")
    for _, row in bdf.head(40).iterrows():
        cols = st.columns([3, 1.5, 1, 1, 0.9, 0.9])
        cols[0].write(f"**{row['match_name']}** ({row['date']}) · {row.get('market', '1X2')}")
        cols[1].write(f"`{row['tip']}` @ **{row['odds']}**")
        cols[2].write(f"₦{row['stake']:.0f}")
        cols[3].write(f"**{row['status']}** ({row['profit']:+.0f})")
        if row["status"] == "Pending":
            if cols[4].button("Won", key=f"w_{row['id']}"): pr.update_bet(row["id"], "Won"); st.rerun()
            if cols[5].button("Lost", key=f"l_{row['id']}"): pr.update_bet(row["id"], "Lost"); st.rerun()
