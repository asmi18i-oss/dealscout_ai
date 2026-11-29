import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime
from urllib.parse import quote, urlparse, urlunparse

import duckdb
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="DealScout AI Pro", page_icon="⚡", layout="wide", initial_sidebar_state="collapsed")

DB_PATH = "dealscout_pro_v4.duckdb"
MODELS = ["gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]


def inject_css():
    st.markdown(
        """<style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap');
        html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }
        #MainMenu, footer { visibility: hidden; }
        .hero-box { background: radial-gradient(circle at top right, #1e1b4b 0%, #0f172a 58%, #022c22 100%); border: 1px solid rgba(99,102,241,0.42); border-radius: 18px; padding: 22px; margin-bottom: 16px; }
        .hero-pill { display: inline-block; background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid rgba(52,211,153,0.45); padding: 3px 11px; border-radius: 999px; font-size: 11px; font-weight: 700; text-transform: uppercase; margin-bottom: 8px; }
        .hero-h1 { color: #f8fafc; font-size: 26px; font-weight: 800; line-height: 1.2; margin: 0 0 8px 0; }
        .hero-p { color: #cbd5e1; font-size: 14px; line-height: 1.5; margin: 0; }
        .verdict-panel { background: rgba(79,70,229,0.14); border-left: 4px solid #6366f1; border-radius: 12px; padding: 14px 16px; margin: 12px 0 16px 0; }
        .pro-card { background: rgba(30,41,59,0.82); border: 1px solid rgba(148,163,184,0.24); border-radius: 16px; padding: 15px; margin-bottom: 12px; }
        .badge-v { background: #4f46e5; color: #fff; font-size: 10px; font-weight: 700; padding: 3px 8px; border-radius: 5px; }
        .badge-m { background: rgba(16,185,129,0.18); color: #34d399; font-size: 10px; font-weight: 700; padding: 3px 8px; border-radius: 5px; float: right; }
        .card-title { color: #f8fafc; font-size: 16px; font-weight: 700; margin: 8px 0 4px 0; }
        .box-pro { background: rgba(16,185,129,0.12); border-left: 3px solid #10b981; padding: 7px 9px; border-radius: 6px; font-size: 12.5px; margin: 8px 0 6px 0; }
        .box-con { background: rgba(245,158,11,0.12); border-left: 3px solid #f59e0b; padding: 7px 9px; border-radius: 6px; font-size: 12.5px; }
        .ads-head { background: rgba(245,158,11,0.16); border: 1px solid rgba(245,158,11,0.4); border-radius: 12px; padding: 10px 12px; margin-bottom: 10px; }
        .ad-card { background: rgba(30,41,59,0.72); border: 1px solid rgba(148,163,184,0.22); border-radius: 12px; padding: 12px; margin-bottom: 6px; }
        .ad-pill { background: rgba(245,158,11,0.2); color: #fbbf24; font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 4px; }
        .gate-box { background: rgba(16,185,129,0.14); border: 1px solid rgba(52,211,153,0.45); border-radius: 14px; padding: 15px; margin-bottom: 12px; }
        .kpi-tile { background: rgba(30,41,59,0.75); border: 1px solid rgba(148,163,184,0.22); border-radius: 12px; padding: 12px; text-align: center; margin-bottom: 10px; }
        </style>""",
        unsafe_allow_html=True,
    )


def get_secret(key: str, default: str = "") -> str:
    try:
        if key in st.secrets and str(st.secrets[key]).strip():
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return os.environ.get(key, "").strip() or default


def init_db():
    with duckdb.connect(DB_PATH) as con:
        con.execute("CREATE SEQUENCE IF NOT EXISTS seq_leads START 1;")
        con.execute("CREATE SEQUENCE IF NOT EXISTS seq_offers START 1;")
        con.execute("CREATE SEQUENCE IF NOT EXISTS seq_ads START 1;")
        con.execute("CREATE TABLE IF NOT EXISTS settings (key VARCHAR PRIMARY KEY, value VARCHAR);")
        con.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_leads'),
                creator_slug VARCHAR, contact VARCHAR, contact_type VARCHAR,
                target_budget VARCHAR, query VARCHAR, category VARCHAR,
                consent BOOLEAN, created_at TIMESTAMP
            );
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS hybrid_offers (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_offers'),
                keyword_tag VARCHAR, title VARCHAR, platform VARCHAR,
                commission_note VARCHAR, affiliate_url VARCHAR
            );
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS sidebar_ads (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_ads'),
                badge VARCHAR, title VARCHAR, highlight VARCHAR,
                store VARCHAR, product_or_url VARCHAR
            );
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS creators (
                slug VARCHAR PRIMARY KEY, display_name VARCHAR,
                amazon_tag VARCHAR, cuelinks_id VARCHAR, created_at TIMESTAMP
            );
        """)

        cfg_pairs = [
            ("BRAND_NAME", "brand_name", "DealScout AI"),
            ("AMAZON_TAG", "amazon_tag", "yourtag-21"),
            ("CUELINKS_ID", "cuelinks_id", "123456"),
            ("ADMIN_PASSWORD", "admin_password", "admin123"),
            ("TELEGRAM_BOT_TOKEN", "telegram_bot_token", ""),
            ("TELEGRAM_CHAT_ID", "telegram_chat_id", ""),
            ("RAZORPAY_LINK", "razorpay_link", ""),
        ]
        for s_key, db_key, fallback in cfg_pairs:
            sec = get_secret(s_key, "")
            if sec:
                con.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", [db_key, sec])
            else:
                con.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", [db_key, fallback])

        if con.execute("SELECT COUNT(*) FROM hybrid_offers").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO hybrid_offers (keyword_tag, title, platform, commission_note, affiliate_url) VALUES (?, ?, ?, ?, ?)",
                [
                    ("video,edit,reels,youtube,ai", "AI Video & Reels Auto-Editor Pro", "PartnerStack SaaS", "30% Recurring", "https://example.com/ai-video"),
                    ("hosting,website,blog,domain", "Cloud Web Hosting + Free Domain", "Impact Partner", "40% Commission", "https://example.com/hosting"),
                    ("credit card,cashback,finance,bank", "Lifetime Free Cashback Credit Card", "Cuelinks Finance", "₹1,200 CPL", "https://example.com/card"),
                ],
            )

        if con.execute("SELECT COUNT(*) FROM sidebar_ads").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO sidebar_ads (badge, title, highlight, store, product_or_url) VALUES (?, ?, ?, ?, ?)",
                [
                    ("🔥 TRENDING", "Kids & Baby Winter Hooded Jacket", "Soft warm fleece lining & lightweight comfort.", "Amazon", "Baby winter hooded jacket warm fleece"),
                    ("⚡ TOP RATED", "Wireless Collar Mic for Reels & YouTube", "Noise cancellation + plug & play Type-C support.", "Amazon", "Wireless collar microphone for YouTube Reels"),
                    ("✨ BESTSELLER", "Warm White LED Curtain String Lights", "8 flashing modes for bedroom & festive decor.", "Flipkart", "Warm white LED curtain string lights"),
                    ("🎧 HOT DEAL", "ANC True Wireless Earbuds Pro", "Deep bass, low-latency mode & long battery.", "Amazon", "ANC true wireless earbuds deep bass"),
                    ("🚀 CREATOR PICK", "Foldable Tripod Stand with Ring Light", "360 phone holder & 3 lighting modes for videos.", "Flipkart", "Tripod stand with ring light for video"),
                    ("🏠 HOME PICK", "Portable USB Rechargeable Mini Blender", "Stainless steel blades for quick shakes.", "Amazon", "Portable USB rechargeable mini blender"),
                ],
            )


def get_settings() -> dict:
    with duckdb.connect(DB_PATH) as con:
        return dict(con.execute("SELECT key, value FROM settings").fetchall())


def update_setting(key: str, value: str):
    with duckdb.connect(DB_PATH) as con:
        con.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", [key, value.strip()])


def get_profile(base: dict) -> dict:
    slug = st.query_params.get("creator", "main").strip().lower()
    if slug and slug != "main":
        with duckdb.connect(DB_PATH) as con:
            row = con.execute("SELECT slug, display_name, amazon_tag, cuelinks_id FROM creators WHERE slug = ?", [slug]).fetchone()
            if row:
                return {
                    "slug": row[0],
                    "brand_name": f"{row[1]} × {base.get('brand_name', 'DealScout AI')}",
                    "amazon_tag": row[2] or base.get("amazon_tag", "yourtag-21"),
                    "cuelinks_id": row[3] or base.get("cuelinks_id", "123456"),
                }
    return {
        "slug": "main",
        "brand_name": base.get("brand_name", "DealScout AI"),
        "amazon_tag": base.get("amazon_tag", "yourtag-21"),
        "cuelinks_id": base.get("cuelinks_id", "123456"),
    }


def make_aff_link(item: str, store: str, profile: dict, lead_id: int = 0) -> str:
    amz = profile.get("amazon_tag", "yourtag-21")
    cue = profile.get("cuelinks_id", "123456")
    slug = profile.get("slug", "main")
    txt = item.strip()

    if txt.startswith(("http://", "https://")):
        p = urlparse(txt)
        if "amazon." in p.netloc.lower() or "amzn." in p.netloc.lower():
            m = re.search(r"/(?:dp|gp/product|aw/d)/([A-Z0-9]{10})", p.path)
            if m:
                return f"https://www.amazon.in/dp/{m.group(1)}?tag={amz}"
            q = re.sub(r"[^a-zA-Z0-9]+", " ", p.path).strip() or "deals"
            return f"https://www.amazon.in/s?k={quote(q)}&tag={amz}"
        clean = quote(urlunparse((p.scheme, p.netloc, p.path, "", "", "")), safe="")
        return f"https://linksredirect.com/?cid={cue}&source=linkkit&sub1={slug}_lead_{lead_id}&url={clean}"

    q_enc = quote(txt)
    if store.lower() == "flipkart":
        fk = quote(f"https://www.flipkart.com/search?q={q_enc}", safe="")
        return f"https://linksredirect.com/?cid={cue}&source=linkkit&sub1={slug}_lead_{lead_id}&url={fk}"
    return f"https://www.amazon.in/s?k={q_enc}&tag={amz}"


def get_api_key() -> str:
    return get_secret("GEMINI_API_KEY", "") or st.session_state.get("temp_api_key", "").strip()


def run_gemini(prompt: str, api_key: str, as_json: bool = False) -> str:
    client = genai.Client(api_key=api_key)
    ordered = list(MODELS)
    cur = st.session_state.get("active_model")
    if cur in ordered:
        ordered.remove(cur)
        ordered.insert(0, cur)
    last_err = None
    for m in ordered:
        try:
            cfg = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.35) if as_json else types.GenerateContentConfig(temperature=0.6)
            res = client.models.generate_content(model=m, contents=prompt, config=cfg)
            if res and res.text:
                st.session_state.active_model = m
                return res.text
        except Exception as e:
            last_err = e
    raise RuntimeError(f"AI unavailable: {last_err}")


def strip_prices(text: str) -> str:
    return re.sub(r"(?:₹|Rs\.?|INR)\s?[\d,]+(?:\.\d+)?", "Latest Deal Price", str(text), flags=re.IGNORECASE)


def analyze_query(query: str, api_key: str) -> dict:
    prompt = f"""
    Analyze this Indian shopping/software/finance query or URL: "{query}"
    Rules:
    1. category: ECOMMERCE, SOFTWARE_SAAS, or FINANCE.
    2. verdict: 2-sentence Hinglish buying advice.
    3. Recommend 3 best options in India. NEVER include exact prices or currency numbers.
    4. store: "Amazon" or "Flipkart" for ECOMMERCE, else "Official Partner".
    Return ONLY JSON:
    {{"category":"ECOMMERCE","verdict":"...","products":[{{"name":"...","store":"Amazon","badge_tag":"TOP PICK","match_score":95,"best_for":"...","pros":"...","cons":"..."}}]}}
    """
    raw = run_gemini(prompt, api_key, as_json=True).strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    data = json.loads(raw)
    data["verdict"] = strip_prices(data.get("verdict", ""))
    for p in data.get("products", []):
        p["name"] = strip_prices(p.get("name", "Top Option"))
        p["pros"] = strip_prices(p.get("pros", ""))
        p["cons"] = strip_prices(p.get("cons", ""))
    return data


def draw_side_ads(profile: dict):
    with duckdb.connect(DB_PATH) as con:
        ads = con.execute("SELECT id, badge, title, highlight, store, product_or_url FROM sidebar_ads ORDER BY id ASC").fetchall()

    st.markdown(
        '<div class="ads-head"><b style="color:#fbbf24;font-size:13px;">🟢 SPONSORED DEALS</b><br><span style="font-size:11px;color:#cbd5e1;">Auto-changes every 20 seconds</span></div>',
        unsafe_allow_html=True,
    )
    if not ads:
        return
    slot = int(time.time() // 20) + st.session_state.get("ad_shift", 0)
    picks = [ads[(slot + i) % len(ads)] for i in range(min(3, len(ads)))]
    for idx, ad in enumerate(picks):
        aid, badge, title, desc, store, link_or_q = ad
        url = make_aff_link(link_or_q, store, profile, 0)
        st.markdown(
            f'<div class="ad-card"><span class="ad-pill">{badge}</span> <span style="font-size:11px;color:#94a3b8;float:right;">{store}</span><div style="font-weight:700;font-size:14px;margin:6px 0 3px 0;">{title}</div><div style="font-size:12px;color:#cbd5e1;">{desc}</div></div>',
            unsafe_allow_html=True,
        )
        st.link_button(f"🛒 Check Latest Price ({store})", url, key=f"ad_{aid}_{idx}_{slot}", use_container_width=True)

    if st.button("🔄 Next Deals", key=f"nxt_{slot}", use_container_width=True):
        st.session_state.ad_shift = st.session_state.get("ad_shift", 0) + 1


if hasattr(st, "fragment"):
    @st.fragment(run_every=20)
    def rotating_ads_box(profile: dict):
        draw_side_ads(profile)
else:
    def rotating_ads_box(profile: dict):
        draw_side_ads(profile)


inject_css()
init_db()
settings = get_settings()
profile = get_profile(settings)

for k, v in [("ai_res", None), ("last_q", ""), ("unlocked", False), ("lead_id", 0), ("admin_ok", False), ("active_model", MODELS[0]), ("promo", None), ("ad_shift", 0)]:
    if k not in st.session_state:
        st.session_state[k] = v

tab_home, tab_saas, tab_admin = st.tabs(["⚡ AI Deal Finder", "🚀 Creator SaaS", "🔐 Admin Panel"])

with tab_home:
    col_left, col_right = st.columns([2.3, 1], gap="large")
    with col_left:
        st.markdown(
            f'<div class="hero-box"><div class="hero-pill">⚡ {profile["brand_name"]}</div><div class="hero-h1">Kharidne Se Pehle AI Se Sahi Salah Lein</div><p class="hero-p">Apni zaroorat likhein ya Amazon/Flipkart link paste karein — AI 5 second mein best comparison aur deal links dega.</p></div>',
            unsafe_allow_html=True,
        )
        b1, b2, b3 = st.columns(3)
        if b1.button("🧥 Baby jacket under 600", use_container_width=True):
            st.session_state.q_fill = "Best warm baby winter jacket under 600"
        if b2.button("🎬 AI video editor", use_container_width=True):
            st.session_state.q_fill = "Best AI video editing tool for Reels"
        if b3.button("💳 Cashback credit card", use_container_width=True):
            st.session_state.q_fill = "Best lifetime free cashback credit card"

        q_in = st.text_input("Aap kya dhoondh rahe hain?", value=st.session_state.get("q_fill", ""), placeholder="e.g., Wireless mic under 1500 OR https://www.amazon.in/dp/...")
        if st.button("🔍 AI Se Best Options Compare Karein", type="primary", use_container_width=True):
            key = get_api_key()
            if not key:
                st.error("⚠️ GEMINI_API_KEY missing hai! Admin Panel mein set karein.")
            elif not q_in.strip():
                st.warning("Kripya apni zaroorat ya link likhein.")
            else:
                with st.spinner("🤖 AI best products compare kar raha hai..."):
                    try:
                        st.session_state.ai_res = analyze_query(q_in, key)
                        st.session_state.last_q = q_in
                        st.session_state.unlocked = False
                    except Exception as e:
                        st.error(f"AI Busy: {e}")

        if st.session_state.ai_res:
            res = st.session_state.ai_res
            st.markdown(f'<div class="verdict-panel"><b>🤖 AI Verdict:</b> {res.get("verdict", "")}</div>', unsafe_allow_html=True)
            prods = res.get("products", [])
            if prods:
                p_cols = st.columns(len(prods))
                for i, p in enumerate(prods):
                    with p_cols[i]:
                        st.markdown(
                            f'<div class="pro-card"><span class="badge-v">#{i+1} {p.get("badge_tag","PICK")}</span><span class="badge-m">⚡ {p.get("match_score",92)}% Match</span><div class="card-title">{p.get("name","")}</div><div style="font-size:12px;color:#94a3b8;">🏪 {p.get("store","Amazon")} • 🎯 {p.get("best_for","")}</div><div class="box-pro">✅ <b>Pros:</b> {p.get("pros","")}</div><div class="box-con">⚠️ <b>Cons:</b> {p.get("cons","")}</div></div>',
                            unsafe_allow_html=True,
                        )
            st.divider()
            if not st.session_state.unlocked:
                st.markdown('<div class="gate-box"><b>🔒 Direct Deal Links & Price-Drop Alert Unlock Karein</b><br><span style="font-size:13px;color:#cbd5e1;">Verified store buttons kholne ke liye apna WhatsApp, Email ya Telegram darj karein:</span></div>', unsafe_allow_html=True)
                with st.form("lead_form"):
                    c1, c2, c3 = st.columns([1, 2, 1])
                    ch = c1.selectbox("Channel", ["WhatsApp", "Email", "Telegram"])
                    ct = c2.text_input("Number / Email / Username", placeholder="+919876543210 ya name@gmail.com")
                    bg = c3.text_input("Target Budget", placeholder="Under 500")
                    ok_c = st.checkbox("Main direct buying links aur price-drop alerts paane ki anumati deta/deti hoon.")
                    if st.form_submit_button("🔓 Unlock Verified Deals", type="primary", use_container_width=True):
                        if not ct.strip() or not ok_c:
                            st.error("Contact aur consent checkbox dono zaroori hain.")
                        else:
                            with duckdb.connect(DB_PATH) as con:
                                lid = con.execute(
                                    "INSERT INTO leads (creator_slug, contact, contact_type, target_budget, query, category, consent, created_at) VALUES (?,?,?,?,?,?,?,?) RETURNING id",
                                    [profile["slug"], ct.strip(), ch, bg.strip(), st.session_state.last_q, res.get("category", "ECOMMERCE"), True, datetime.now()],
                                ).fetchone()[0]
                            st.session_state.lead_id = lid
                            st.session_state.unlocked = True
                            st.rerun()
            else:
                st.success("✅ Deals Unlocked! Latest price check karne ke liye click karein:")
                if st.session_state.last_q.strip().startswith("http"):
                    st.link_button("🎯 Open Your Searched Product Deal", make_aff_link(st.session_state.last_q, "Amazon", profile, st.session_state.lead_id), type="primary", use_container_width=True)
                if prods:
                    b_cols = st.columns(len(prods))
                    for i, p in enumerate(prods):
                        with b_cols[i]:
                            st.link_button(f"🛒 Latest Price: {p.get('name','')[:22]}", make_aff_link(p.get("name", ""), p.get("store", "Amazon"), profile, st.session_state.lead_id), use_container_width=True)
                with duckdb.connect(DB_PATH) as con:
                    offers = con.execute("SELECT title, platform, affiliate_url, keyword_tag FROM hybrid_offers").fetchall()
                q_low = st.session_state.last_q.lower()
                for title, plat, url, tags in offers:
                    if any(t.strip().lower() in q_low for t in tags.split(",") if t.strip()):
                        sep = "&" if "?" in url else "?"
                        st.link_button(f"🚀 {title} ({plat})", f"{url}{sep}sub1={profile['slug']}_lead_{st.session_state.lead_id}", use_container_width=True)

        st.divider()
        st.caption("**Affiliate Disclosure:** As an Amazon Associate, I earn from qualifying purchases. Kuch links affiliate links hain.")

    with col_right:
        rotating_ads_box(profile)

with tab_saas:
    st.subheader("🚀 Apna AI Shopping Assistant Page Banayein")
    with st.form("creator_form"):
        cn = st.text_input("Channel / Brand Name", placeholder="TechWithRahul")
        cs = st.text_input("Username (bina space)", placeholder="rahul")
        ca = st.text_input("Amazon Associate Tag", placeholder="rahul-21")
        cc = st.text_input("Cuelinks / EarnKaro ID", placeholder="789456")
        if st.form_submit_button("✨ Create My Storefront", type="primary", use_container_width=True):
            clean = re.sub(r"[^a-z0-9_-]", "", cs.strip().lower())
            if cn.strip() and clean and clean != "main":
                with duckdb.connect(DB_PATH) as con:
                    con.execute("INSERT OR REPLACE INTO creators VALUES (?,?,?,?,?)", [clean, cn.strip(), ca.strip(), cc.strip(), datetime.now()])
                st.success(f"✅ Storefront Ready! URL ke end mein `?creator={clean}` lagayein.")
            else:
                st.error("Valid name aur username daalein.")

with tab_admin:
    st.subheader("🔐 Admin Control Center")
    if not st.session_state.admin_ok:
        with st.form("adm_login"):
            pw = st.text_input("Admin Password (Default: admin123)", type="password")
            if st.form_submit_button("🔓 Login", type="primary", use_container_width=True):
                if pw in {settings.get("admin_password", "admin123"), get_secret("ADMIN_PASSWORD", "admin123")}:
                    st.session_state.admin_ok = True
                    st.rerun()
                else:
                    st.error("Galat password!")
    else:
        if st.button("🚪 Logout"):
            st.session_state.admin_ok = False
            st.rerun()

        with duckdb.connect(DB_PATH) as con:
            leads_df = con.execute("SELECT * FROM leads ORDER BY created_at DESC").df()
        k1, k2 = st.columns(2)
        k1.markdown(f'<div class="kpi-tile"><b style="font-size:22px;color:#34d399;">{len(leads_df)}</b><br><span style="font-size:11px;color:#94a3b8;">TOTAL LEADS</span></div>', unsafe_allow_html=True)
        k2.markdown(f'<div class="kpi-tile"><b style="font-size:15px;color:#818cf8;">{st.session_state.active_model}</b><br><span style="font-size:11px;color:#94a3b8;">ACTIVE AI MODEL</span></div>', unsafe_allow_html=True)

        t_crm, t_ads, t_off, t_cfg, t_tg = st.tabs(["👥 Leads", "📢 Side Ads", "💎 Offers", "⚙️ Settings", "🎬 Promo & Telegram"])

        with t_crm:
            st.dataframe(leads_df, use_container_width=True)
            if not leads_df.empty:
                st.download_button("📥 Download CSV", leads_df.to_csv(index=False).encode("utf-8"), "leads.csv", "text/csv", use_container_width=True)

        with t_ads:
            with st.form("add_ad"):
                ab = st.text_input("Badge", value="🔥 HOT DEAL")
                at = st.text_input("Product Title")
                ah = st.text_input("Short Highlight")
                ast_s = st.selectbox("Store", ["Amazon", "Flipkart", "Official Partner"])
                au = st.text_input("Product Keyword OR URL")
                if st.form_submit_button("➕ Add Rotating Side Ad", type="primary", use_container_width=True):
                    if at.strip() and au.strip():
                        with duckdb.connect(DB_PATH) as con:
                            con.execute("INSERT INTO sidebar_ads (badge, title, highlight, store, product_or_url) VALUES (?,?,?,?,?)", [ab, at.strip(), ah.strip(), ast_s, au.strip()])
                        st.success("Ad added!")
                        st.rerun()
            with duckdb.connect(DB_PATH) as con:
                adf = con.execute("SELECT * FROM sidebar_ads ORDER BY id DESC").df()
            st.dataframe(adf, use_container_width=True)
            if not adf.empty:
                did = st.number_input("Delete Ad ID", min_value=1, step=1)
                if st.button("🗑️ Delete Ad"):
                    with duckdb.connect(DB_PATH) as con:
                        con.execute("DELETE FROM sidebar_ads WHERE id = ?", [int(did)])
                    st.rerun()

        with t_off:
            with st.form("add_off"):
                ot = st.text_input("Keywords (comma separated)")
                oti = st.text_input("Offer Title")
                op = st.text_input("Platform")
                oc = st.text_input("Commission Note")
                ou = st.text_input("Affiliate URL")
                if st.form_submit_button("➕ Add Offer", type="primary", use_container_width=True):
                    if ot and oti and ou:
                        with duckdb.connect(DB_PATH) as con:
                            con.execute("INSERT INTO hybrid_offers (keyword_tag, title, platform, commission_note, affiliate_url) VALUES (?,?,?,?,?)", [ot, oti, op, oc, ou])
                        st.rerun()
            with duckdb.connect(DB_PATH) as con:
                st.dataframe(con.execute("SELECT * FROM hybrid_offers").df(), use_container_width=True)

        with t_cfg:
            with st.form("cfg_form"):
                sb = st.text_input("Brand Name", value=settings.get("brand_name", "DealScout AI"))
                sa = st.text_input("Amazon Associate Tag", value=settings.get("amazon_tag", ""))
                sc = st.text_input("Cuelinks / EarnKaro ID", value=settings.get("cuelinks_id", ""))
                st_tok = st.text_input("Telegram Bot Token", value=settings.get("telegram_bot_token", ""), type="password")
                st_cid = st.text_input("Telegram Channel ID", value=settings.get("telegram_chat_id", ""))
                sp = st.text_input("Admin Password", value=settings.get("admin_password", ""), type="password")
                sg = st.text_input("Gemini API Key (Optional if in Secrets)", value=st.session_state.get("temp_api_key", ""), type="password")
                if st.form_submit_button("💾 Save Settings", type="primary", use_container_width=True):
                    for k_n, v_n in [("brand_name", sb), ("amazon_tag", sa), ("cuelinks_id", sc), ("telegram_bot_token", st_tok), ("telegram_chat_id", st_cid), ("admin_password", sp)]:
                        update_setting(k_n, v_n)
                    if sg.strip():
                        st.session_state.temp_api_key = sg.strip()
                    st.success("Saved!")
                    st.rerun()

        with t_tg:
            pt = st.text_input("Product Topic", placeholder="Best baby winter jackets under 600")
            pu = st.text_input("App URL", value="https://m32cy6vxezdfrh.streamlit.app")
            if st.button("✨ Generate Reels & Telegram Post", type="primary", use_container_width=True):
                key = get_api_key()
                if key and pt.strip():
                    raw = run_gemini(f'Create Hinglish 30s Reels script & Telegram deal post for "{pt}" promoting "{pu}". No static prices. Return JSON {{"reels":"...","tg":"..."}}', key, as_json=True)
                    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
                    st.session_state.promo = json.loads(raw)
            if st.session_state.promo:
                st.text_area("Reels Script", value=st.session_state.promo.get("reels", ""), height=140)
                tg_txt = st.text_area("Telegram Post", value=st.session_state.promo.get("tg", ""), height=130)
                if st.button("🚀 Send to Telegram Channel"):
                    tok, cid = settings.get("telegram_bot_token", ""), settings.get("telegram_chat_id", "")
                    if tok and cid:
                        req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=urllib.parse.urlencode({"chat_id": cid, "text": tg_txt}).encode(), method="POST")
                        urllib.request.urlopen(req, timeout=10)
                        st.success("Posted to Telegram!")
                    else:
                        st.warning("Settings mein Telegram Token aur Channel ID save karein.")
# === END OF CODE ===
