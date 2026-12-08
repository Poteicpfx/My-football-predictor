from db_and_odds import *

def to_wat(iso_str):
    try:
        s = str(iso_str or "").strip()
        if not s: return "", ""
        if len(s) == 10: return s, "TBD"
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
        wat = dt.astimezone(timezone(timedelta(hours=1)))
        return wat.strftime("%Y-%m-%d"), wat.strftime("%H:%M WAT")
    except Exception:
        return str(iso_str)[:10], str(iso_str)[11:16]

def _parse_espn(events, fb="Soccer"):
    out = []
    for ev in events:
        comp = (ev.get("competitions") or [{}])[0]; cs = comp.get("competitors") or []
        hc = next((c for c in cs if c.get("homeAway") == "home"), None)
        ac = next((c for c in cs if c.get("homeAway") == "away"), None)
        if not hc or not ac: continue
        ht, at = hc.get("team") or {}, ac.get("team") or {}
        hn, an = ht.get("displayName"), at.get("displayName")
        if not hn or not an: continue
        sti = (comp.get("status") or {}).get("type") or {}
        o1, ox, o2, bk = extract_comp_odds(comp)
        lgl = ev.get("leagues") or []
        lgn = lgl[0].get("name") if lgl and isinstance(lgl[0], dict) else None
        lg = (ev.get("season") or {}).get("slug") or lgn or fb
        d_wat, t_wat = to_wat(ev.get("date"))
        out.append({
            "EventId": str(ev.get("id") or ""),
            "DateTime": f"{d_wat} {t_wat}".strip(), "DateWAT": d_wat, "TimeWAT": t_wat,
            "League": lg, "Home": hn, "Away": an,
            "LogoH": ht.get("logo", ""), "LogoA": at.get("logo", ""),
            "Status": sti.get("shortDetail", "Scheduled"),
            "1": o1, "X": ox, "2": o2, "Bookie": bk,
            "LeagueId": None, "IsFinished": sti.get("state") == "post",
        })
    return out

def _guess_espn_slug(league_hint):
    s = str(league_hint or "").lower()
    mapping = [
        ("champions league", "uefa.champions"), ("europa league", "uefa.europa"),
        ("conference", "uefa.europa.conf"), ("nations league", "uefa.nations"),
        ("copa del rey", "esp.copa_del_rey"), ("dfb", "ger.dfb_pokal"),
        ("premier league", "eng.1"), ("english-premier", "eng.1"),
        ("championship", "eng.2"), ("laliga", "esp.1"), ("la liga", "esp.1"),
        ("bundesliga", "ger.1"), ("serie a", "ita.1"), ("ligue 1", "fra.1"),
        ("eredivisie", "ned.1"), ("primeira", "por.1"), ("liga portugal", "por.1"),
        ("world cup", "fifa.world"), ("afcon", "caf.nations"),
    ]
    for kw, slug in mapping:
        if kw in s: return slug
    return ""

@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_espn_news(slug):
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/news?limit=25", timeout=10)
        return r.json().get("articles", []) if r.status_code == 200 else []
    except Exception:
        return []

@st.cache_data(ttl=600, show_spinner=False)
def _fetch_espn_summary(slug, event_id):
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={event_id}", timeout=10)
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}

def load_team_news_and_lineup(home, away, league_hint="", event_id=""):
    slug = _guess_espn_slug(league_hint)
    info = {"headlines": [], "lineups": [], "injuries": []}
    if not slug:
        return info

    stop = {"fc", "cf", "sc", "ac", "afc", "club", "city", "united", "real", "sporting", "athletic"}
    words = set()
    for tm in (home, away):
        for w in norm_t(tm).split():
            if len(w) >= 4 and w not in stop: words.add(w)

    inj_kw = ("injur", "out", "doubt", "suspend", "ban", "miss", "return", "fit", "lineup", "start", "xi", "blow")
    scored = []
    for art in _fetch_espn_news(slug):
        hl = str(art.get("headline") or "")
        desc = str(art.get("description") or "")
        txt = (hl + " " + desc).lower()
        if any(w in txt for w in words):
            prio = 1 if any(k in txt for k in inj_kw) else 0
            scored.append((prio, hl))
    scored.sort(key=lambda x: x[0], reverse=True)
    info["headlines"] = [h for _, h in scored[:4]]

    if event_id:
        summ = _fetch_espn_summary(slug, event_id)
        for ros in summ.get("rosters") or []:
            tname = (ros.get("team") or {}).get("displayName", "Team")
            form_t = ros.get("formation", "")
            starters = [((p.get("athlete") or {}).get("displayName", "")) for p in (ros.get("roster") or []) if p.get("starter")]
            starters = [x for x in starters if x]
            if starters:
                f_lbl = f" ({form_t})" if form_t else ""
                info["lineups"].append(f"{tname}{f_lbl}: {', '.join(starters[:11])}")
        for inj in summ.get("injuries") or []:
            tname = (inj.get("team") or {}).get("displayName", "Team")
            items = [f"{(x.get('athlete') or {}).get('displayName','Player')} ({x.get('status','Out')})" for x in (inj.get("injuries") or [])[:5]]
            if items:
                info["injuries"].append(f"{tname}: {', '.join(items)}")
    return info

@st.cache_data(ttl=900, show_spinner=False)
def load_espn_by_date(date_str):
    last_err = ""
    for host in ["site.api.espn.com", "site.web.api.espn.com"]:
        try:
            r = requests.get(f"https://{host}/apis/site/v2/sports/soccer/all/scoreboard?dates={date_str}", timeout=15)
            if r.status_code == 200:
                games = _parse_espn(r.json().get("events", []))
                if games: return games, ""
            else: last_err = f"HTTP {r.status_code}"
        except Exception as e: last_err = str(e)
    games, seen = [], set()
    for name, slug in list(SCAN_LEAGUES.items()) + [("World Cup", "fifa.world"), ("AFCON", "caf.nations")]:
        try:
            r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={date_str}", timeout=8)
            if r.status_code == 200:
                for g in _parse_espn(r.json().get("events", []), name):
                    if (g["Home"], g["Away"]) not in seen: seen.add((g["Home"], g["Away"])); games.append(g)
        except Exception: pass
    return (games, "") if games else ([], f"No ESPN fixtures found for {date_str} ({last_err or 'off-day'}).")

@st.cache_data(ttl=1800)
def load_espn(slug):
    base = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
    seen, fin, up = set(), [], {}
    for w in [None, "202612", "202611", "202610", "202609"]:
        try:
            r = requests.get(base if w is None else f"{base}?dates={w}", timeout=12)
            if r.status_code != 200: continue
            for ev in r.json().get("events", []):
                eid = ev.get("id")
                if eid in seen: continue
                seen.add(eid)
                comp = (ev.get("competitions") or [{}])[0]; cs = comp.get("competitors") or []
                hc = next((c for c in cs if c.get("homeAway") == "home"), None)
                ac = next((c for c in cs if c.get("homeAway") == "away"), None)
                if not hc or not ac: continue
                hn, an = (hc.get("team") or {}).get("displayName"), (ac.get("team") or {}).get("displayName")
                if not hn or not an: continue
                d_wat, _ = to_wat(ev.get("date"))
                st_s = ((comp.get("status") or {}).get("type") or {}).get("state", "")
                if st_s == "post":
                    try: fin.append({"Date": d_wat, "HomeTeam": hn, "AwayTeam": an, "FTHG": int(float(hc.get("score") or 0)), "FTAG": int(float(ac.get("score") or 0))})
                    except (ValueError, TypeError): pass
                elif st_s == "pre":
                    o1, ox, o2, bk = extract_comp_odds(comp); up[(d_wat, hn, an)] = (d_wat, hn, an, o1, ox, o2, bk)
        except Exception: pass
    df = pd.DataFrame(fin)
    if not df.empty: df["DateParsed"] = pd.to_datetime(df["Date"], errors="coerce"); df = df.sort_values("DateParsed").reset_index(drop=True)
    return df, sorted(up.values(), key=lambda x: x[0])[:35], ""

@st.cache_data(ttl=900)
def load_goal_by_date(date_iso, key):
    hdr = {"Authorization": f"Bearer {key.strip()}"}; items, err = [], ""
    for off in [0, 100, 200, 300]:
        try:
            r = requests.get(f"https://api.goal-api.com/v1/fixtures/date/{date_iso}", params={"limit": 100, "offset": off}, headers=hdr, timeout=15)
            if r.status_code == 401: return [], "Invalid GOAL API key."
            if r.status_code != 200: err = f"GOAL API {r.status_code}"; break
            p = r.json(); data = p.get("data") or []; items.extend(data)
            if not (p.get("pagination") or {}).get("hasMore", False) or len(data) < 100: break
        except Exception as e: err = str(e); break
    games = []
    for m in items:
        ht, at = m.get("homeTeam") or {}, m.get("awayTeam") or {}
        h, a = ht.get("name") or m.get("homeTeamName"), at.get("name") or m.get("awayTeamName")
        if not h or not a: continue
        per, stt = str(m.get("matchPeriod") or "").upper(), str(m.get("matchStatus") or "").upper()
        is_fin = per == "FINISHED" or stt in ("FINISHED", "FT", "AET", "PEN", "AFTER PEN.", "PLAYED")
        d_wat, t_wat = to_wat(m.get("kickoffUtc") or date_iso)
        games.append({
            "EventId": "", "DateTime": f"{d_wat} {t_wat}".strip(), "DateWAT": d_wat, "TimeWAT": t_wat,
            "League": (m.get("league") or {}).get("name") or m.get("leagueName") or "League",
            "Home": h, "Away": a, "LogoH": ht.get("logo") or "", "LogoA": at.get("logo") or "",
            "Status": m.get("matchStatus") or "Scheduled", "1": None, "X": None, "2": None, "Bookie": "",
            "LeagueId": (m.get("league") or {}).get("id") or m.get("leagueId"), "IsFinished": is_fin,
        })
    return games, ("" if items or not err else err)

@st.cache_data(ttl=3600)
def load_goal_results_fast(lid, key):
    try:
        r = requests.get(f"https://api.goal-api.com/v1/leagues/{lid}/results", params={"limit": 100}, headers={"Authorization": f"Bearer {key.strip()}"}, timeout=10)
        if r.status_code != 200: return pd.DataFrame()
        rows = []
        for m in r.json().get("data") or []:
            h, a = (m.get("homeTeam") or {}).get("name") or m.get("homeTeamName"), (m.get("awayTeam") or {}).get("name") or m.get("awayTeamName")
            hs = m.get("homeScore") if m.get("homeScore") is not None else m.get("homeTeamScore")
            as_ = m.get("awayScore") if m.get("awayScore") is not None else m.get("awayTeamScore")
            if h and a and hs is not None and as_ is not None:
                try: rows.append({"Date": (m.get("kickoffUtc") or "")[:10], "HomeTeam": h, "AwayTeam": a, "FTHG": int(float(hs)), "FTAG": int(float(as_))})
                except (ValueError, TypeError): pass
        df = pd.DataFrame(rows)
        if not df.empty: df["DateParsed"] = pd.to_datetime(df["Date"], errors="coerce"); df = df.sort_values("DateParsed").reset_index(drop=True)
        return df
    except Exception: return pd.DataFrame()

@st.cache_data(ttl=3600)
def load_main_csv(code):
    frames = []
    for s in ["2526", "2627"]:
        try:
            d = pd.read_csv(f"https://www.football-data.co.uk/mmz4281/{s}/{code}.csv", encoding="latin1").dropna(subset=["HomeTeam","AwayTeam","FTHG","FTAG"])
            d["Season"] = s; frames.append(d)
        except Exception: pass
    if not frames: return pd.DataFrame(), [], "Could not download CSV."
    f = pd.concat(frames, ignore_index=True); f["FTHG"], f["FTAG"] = f["FTHG"].astype(int), f["FTAG"].astype(int); f["DateParsed"] = pd.to_datetime(f["Date"], dayfirst=True, errors="coerce")
    return f.sort_values("DateParsed").reset_index(drop=True), [], ""

@st.cache_data(ttl=3600)
def load_world_csv(code):
    try:
        d = pd.read_csv(f"https://www.football-data.co.uk/new/{code}.csv", encoding="latin1").rename(columns={"Home":"HomeTeam","Away":"AwayTeam","HG":"FTHG","AG":"FTAG"}).dropna(subset=["HomeTeam","AwayTeam","FTHG","FTAG"]).tail(800)
        d["FTHG"], d["FTAG"] = d["FTHG"].astype(int), d["FTAG"].astype(int); d["DateParsed"] = pd.to_datetime(d["Date"], dayfirst=True, errors="coerce")
        return d.sort_values("DateParsed").reset_index(drop=True), [], ""
    except Exception: return pd.DataFrame(), [], "Could not download CSV."

@st.cache_data(ttl=3600)
def search_goal_leagues(q, key):
    try:
        r = requests.get("https://api.goal-api.com/v1/leagues", params={"search": q, "limit": 50}, headers={"Authorization": f"Bearer {key.strip()}"}, timeout=15)
        return r.json().get("data", []) if r.status_code == 200 else []
    except Exception: return []

@st.cache_data(ttl=1800)
def load_goal_fixtures(lid, key):
    hdr, items, ok, lerr = {"Authorization": f"Bearer {key.strip()}"}, [], False, ""
    now = datetime.now(timezone.utc)
    plan = [(f"https://api.goal-api.com/v1/leagues/{lid}/fixtures",{"limit":100}), (f"https://api.goal-api.com/v1/leagues/{lid}/results",{"limit":100}), ("https://api.goal-api.com/v1/fixtures",{"leagueId":lid,"from":(now-timedelta(days=90)).strftime("%Y-%m-%d"),"to":(now+timedelta(days=21)).strftime("%Y-%m-%d"),"limit":100})]
    for url, bp in plan:
        for off in [0, 100]:
            try:
                r = requests.get(url, params={**bp, "offset": off}, headers=hdr, timeout=15)
                if r.status_code == 401: return pd.DataFrame(), [], "Invalid GOAL API key."
                if r.status_code != 200: lerr = f"API {r.status_code}"; break
                ok = True; p = r.json(); d = p.get("data") or []; items.extend(d)
                if not (p.get("pagination") or {}).get("hasMore", False) or len(d) < 100: break
            except Exception as e: lerr = str(e); break
    fin, up, sf, su = [], [], set(), set()
    for m in items:
        h, a = (m.get("homeTeam") or {}).get("name") or m.get("homeTeamName"), (m.get("awayTeam") or {}).get("name") or m.get("awayTeamName")
        if not h or not a: continue
        d_wat, _ = to_wat(m.get("kickoffUtc") or m.get("matchDate"))
        hs = m.get("homeScore") if m.get("homeScore") is not None else m.get("homeTeamScore")
        as_ = m.get("awayScore") if m.get("awayScore") is not None else m.get("awayTeamScore")
        per, stt = str(m.get("matchPeriod") or "").upper(), str(m.get("matchStatus") or "").upper()
        isf = per == "FINISHED" or stt in ("FINISHED","FT","AET","PEN","AFTER PEN.","PLAYED")
        isu = per in ("NOT_STARTED","SCHEDULED") or stt in ("SCHEDULED","NOT_STARTED","NS","TIMED","UPCOMING","")
        if hs is not None and as_ is not None and (isf or (not isu and per != "NOT_STARTED")):
            try:
                if (d_wat, h, a) not in sf: sf.add((d_wat, h, a)); fin.append({"Date":d_wat,"HomeTeam":h,"AwayTeam":a,"FTHG":int(float(hs)),"FTAG":int(float(as_))})
            except (ValueError, TypeError): pass
        elif not isf and (d_wat, h, a) not in su: su.add((d_wat, h, a)); up.append((d_wat, h, a, None, None, None, ""))
    df = pd.DataFrame(fin)
    if not df.empty: df["DateParsed"] = pd.to_datetime(df["Date"], errors="coerce"); df = df.sort_values("DateParsed").reset_index(drop=True)
    return df, sorted(up, key=lambda x: x[0])[:40], ("" if ok else lerr)
