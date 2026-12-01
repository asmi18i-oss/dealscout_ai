import base64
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

DB_PATH = "dealscout_v6.duckdb"
MODELS = ["gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
FALLBACK_IMG = (
    "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='600' height='340'%3E"
    "%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0%25' stop-color='%231e1b4b'/%3E"
    "%3Cstop offset='100%25' stop-color='%23064e3b'/%3E%3C/linearGradient%3E%3C/defs%3E"
    "%3Crect width='100%25' height='100%25' fill='url(%23g)'/%3E"
    "%3Ctext x='50%25' y='46%25' dominant-baseline='middle' text-anchor='middle' fill='%2334d399' "
    "font-family='sans-serif' font-size='22' font-weight='bold'%3EVERIFIED STORE DEAL%3C/text%3E"
    "%3Ctext x='50%25' y='60%25' dominant-baseline='middle' text-anchor='middle' fill='%23cbd5e1' "
    "font-family='sans-serif' font-size='14'%3EClick Below to Check Latest Price%3C/text%3E%3C/svg%3E"
)


def inject_css():
    st.markdown(
        """<style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
        html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }
        #MainMenu, footer { visibility: hidden; }

        /* Top Ticker */
        .top-ticker {
            background: linear-gradient(90deg, rgba(79,70,229,0.22), rgba(16,185,129,0.22));
            border: 1px solid rgba(99,102,241,0.35); border-radius: 10px;
            padding: 8px 14px; font-size: 12.5px; color: #e2e8f0; margin-bottom: 14px;
            display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;
        }

        /* Hero Banner */
        .hero-wrap {
            background: radial-gradient(circle at top right, #312e81 0%, #0f172a 55%, #064e3b 100%);
            border: 1px solid rgba(129,140,248,0.45); border-radius: 20px;
            padding: 24px; margin-bottom: 16px; box-shadow: 0 14px 36px rgba(0,0,0,0.32);
        }
        .hero-pill {
            display: inline-block; background: rgba(16,185,129,0.2); color: #34d399;
            border: 1px solid rgba(52,211,153,0.5); padding: 4px 12px; border-radius: 999px;
            font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.6px; margin-bottom: 10px;
        }
        .hero-h1 { color: #ffffff; font-size: 28px; font-weight: 800; line-height: 1.22; margin: 0 0 8px 0; }
        .hero-p { color: #cbd5e1; font-size: 14.5px; line-height: 1.5; margin: 0; }

        /* Showroom & Ad Picture Cards */
        .pic-card {
            background: linear-gradient(180deg, rgba(30,41,59,0.88) 0%, rgba(15,23,42,0.96) 100%);
            border: 1px solid rgba(148,163,184,0.25); border-radius: 16px; overflow: hidden;
            margin-bottom: 8px; box-shadow: 0 8px 22px rgba(0,0,0,0.24);
        }
        .pic-box { position: relative; width: 100%; height: 155px; background: #0f172a; overflow: hidden; }
        .pic-box img { width: 100%; height: 100%; object-fit: cover; display: block; }
        .tag-tl {
            position: absolute; top: 9px; left: 9px; background: rgba(15,23,42,0.9);
            color: #fbbf24; border: 1px solid rgba(251,191,36,0.45);
            font-size: 10.5px; font-weight: 800; padding: 3px 8px; border-radius: 6px;
        }
        .tag-tr {
            position: absolute; top: 9px; right: 9px; background: rgba(16,185,129,0.92);
            color: #022c22; font-size: 10.5px; font-weight: 800; padding: 3px 8px; border-radius: 6px;
        }
        .pic-body { padding: 13px 14px; }
        .pic-title { color: #f8fafc; font-size: 15px; font-weight: 700; line-height: 1.35; margin-bottom: 5px; }
        .pic-desc { color: #cbd5e1; font-size: 12.5px; line-height: 1.42; }

        /* AI Result Cards */
        .verdict-panel {
            background: linear-gradient(90deg, rgba(79,70,229,0.18), rgba(16,185,129,0.14));
            border: 1px solid rgba(99,102,241,0.4); border-left: 5px solid #6366f1;
            border-radius: 14px; padding: 15px 18px; margin: 14px 0 18px 0; font-size: 14.5px;
        }
        .ai-card {
            background: rgba(30,41,59,0.88); border: 1px solid rgba(148,163,184,0.28);
            border-radius: 16px; padding: 16px; margin-bottom: 12px;
        }
        .badge-v { background: linear-gradient(90deg, #4f46e5, #7c3aed); color: #fff; font-size: 10.5px; font-weight: 700; padding: 3px 9px; border-radius: 6px; }
        .badge-m { background: rgba(16,185,129,0.2); color: #34d399; font-size: 10.5px; font-weight: 700; padding: 3px 9px; border-radius: 6px; float: right; }
        .bar-bg { background: rgba(15,23,42,0.9); border-radius: 999px; height: 6px; width: 100%; margin: 7px 0 10px 0; overflow: hidden; }
        .bar-fill { background: linear-gradient(90deg, #6366f1, #10b981); height: 100%; border-radius: 999px; }
        .box-pro { background: rgba(16,185,129,0.13); border-left: 3px solid #10b981; padding: 8px 10px; border-radius: 7px; font-size: 13px; margin-bottom: 7px; }
        .box-con { background: rgba(245,158,11,0.13); border-left: 3px solid #f59e0b; padding: 8px 10px; border-radius: 7px; font-size: 13px; }

        .ads-head {
            background: linear-gradient(135deg, rgba(245,158,11,0.2), rgba(239,68,68,0.14));
            border: 1px solid rgba(245,158,11,0.45); border-radius: 14px; padding: 12px 14px; margin-bottom: 12px;
        }
        .gate-box {
            background: linear-gradient(135deg, rgba(16,185,129,0.18), rgba(79,70,229,0.2));
            border: 1px solid rgba(52,211,153,0.48); border-radius: 15px; padding: 16px; margin-bottom: 12px;
        }
        .kpi-tile {
            background: rgba(30,41,59,0.8); border: 1px solid rgba(148,163,184,0.25);
            border-radius: 14px; padding: 14px; text-align: center; margin-bottom: 10px;
        }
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
                category VARCHAR, badge VARCHAR, title VARCHAR, highlight VARCHAR,
                store VARCHAR, image_url VARCHAR, product_or_url VARCHAR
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
                "INSERT INTO sidebar_ads (category, badge, title, highlight, store, image_url, product_or_url) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    ("Fashion", "🔥 96% MATCH", "Kids & Baby Winter Hooded Jacket", "Ultra-soft fleece lining, lightweight & windproof warmth.", "Amazon", "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=600&q=80", "Baby winter hooded jacket warm fleece"),
                    ("Gadgets", "⚡ TOP RATED", "Wireless Collar Mic for Reels & YouTube", "Active noise cancellation + plug & play Type-C receiver.", "Amazon", "https://images.unsplash.com/photo-1590602847861-f357a9332bbc?auto=format&fit=crop&w=600&q=80", "Wireless collar microphone for YouTube Reels"),
                    ("Home", "✨ BESTSELLER", "Warm White LED Curtain String Lights", "8 lighting modes for bedroom, balcony & festive decor.", "Flipkart", "https://images.unsplash.com/photo-1513506003901-1e6a229e2d15?auto=format&fit=crop&w=600&q=80", "Warm white LED curtain string lights"),
                    ("Gadgets", "🎧 HOT DEAL", "ANC True Wireless Earbuds Pro", "Deep bass drivers, low-latency gaming & 40h battery.", "Amazon", "https://images.unsplash.com/photo-1590658268037-6bf12165a8df?auto=format&fit=crop&w=600&q=80", "ANC true wireless earbuds deep bass"),
                    ("Gadgets", "🚀 CREATOR PICK", "Foldable Tripod Stand with Ring Light", "360° mobile holder & 3 brightness modes for crisp videos.", "Flipkart", "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=600&q=80", "Tripod stand with ring light for video"),
                    ("Home", "🏠 SMART HOME", "Portable USB Rechargeable Mini Blender", "6 stainless steel blades for smoothies & protein shakes.", "Amazon", "https://images.unsplash.com/photo-1570222094114-d054a817e56b?auto=format&fit=crop&w=600&q=80", "Portable USB rechargeable mini blender"),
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


def analyze_query(query: str, mode: str, api_key: str) -> dict:
    prompt = f"""
    Mode: "{mode}". Analyze this Indian shopping/software/finance input: "{query}"
    Rules:
    1. category: ECOMMERCE, SOFTWARE_SAAS, or FINANCE.
    2. verdict: 2-sentence honest Hinglish buying advice (if URL pasted, tell whether it is worth buying or has better alternatives).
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


def render_pic_card(badge: str, store: str, title: str, desc: str, img_url: str, aff_url: str, btn_key: str):
    final_img = img_url.strip() if img_url and img_url.strip() else FALLBACK_IMG
    st.markdown(
        f"""
        <div class="pic-card">
            <div class="pic-box">
                <img src="{final_img}" alt="{title}" onerror="this.onerror=null;this.src='{FALLBACK_IMG}';"/>
                <span class="tag-tl">{badge}</span>
                <span class="tag-tr">🏪 {store}</span>
            </div>
            <div class="pic-body">
                <div class="pic-title">{title}</div>
                <div class="pic-desc">{desc}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.link_button(f"🛒 Check Latest Price ({store})", aff_url, key=btn_key, use_container_width=True)


def draw_side_ads(profile: dict):
    with duckdb.connect(DB_PATH) as con:
        ads = con.execute("SELECT id, badge, title, highlight, store, image_url, product_or_url FROM sidebar_ads ORDER BY id ASC").fetchall()

    st.markdown(
        '<div class="ads-head"><b style="color:#fbbf24;font-size:13.5px;">🟢 LIVE SPOTLIGHT DEALS</b><br>'
        '<span style="font-size:11.5px;color:#cbd5e1;">Auto-rotates every 20 seconds</span></div>',
        unsafe_allow_html=True,
    )
    if not ads:
        return
    slot = int(time.time() // 20) + st.session_state.get("ad_shift", 0)
    picks = [ads[(slot + i) % len(ads)] for i in range(min(3, len(ads)))]
    for idx, ad in enumerate(picks):
        aid, badge, title, desc, store, img_url, link_or_q = ad
        url = make_aff_link(link_or_q, store, profile, 0)
        render_pic_card(badge, store, title, desc, img_url, url, f"side_{aid}_{idx}_{slot}")

    if st.button("🔄 Next Spotlight Deals", key=f"nxt_{slot}", use_container_width=True):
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

st.markdown(
    f'<div class="top-ticker"><span>⚡ <b>{profile["brand_name"]}</b> — AI Shopping & Deal Intelligence</span><span>🟢 1,420+ Smart Shoppers Saved Money This Week</span></div>',
    unsafe_allow_html=True,
)

tab_home, tab_saas, tab_admin = st.tabs(["⚡ AI Deal Finder & Showroom", "🚀 Creator SaaS", "🔐 Admin Panel"])

with tab_home:
    col_left, col_right = st.columns([2.2, 1.05], gap="large")
    with col_left:
        st.markdown(
            """
            <div class="hero-wrap">
                <span class="hero-pill">✨ AI-Powered Shopping Advisor</span>
                <div class="hero-h1">Kharidne Se Pehle AI Se Asli Sach Jaanein</div>
                <p class="hero-p">Apna budget aur zaroorat likhein, ya kisi bhi Amazon/Flipkart product ka link paste karke 5 second mein unbiased pros, cons aur best deals paayein.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        search_mode = st.radio(
            "Mode Chunein:",
            ["🔍 Best Product Dhoondhein", "🕵️ Link X-Ray (Asli Sach Check Karein)"],
            horizontal=True,
            label_visibility="collapsed",
        )

        placeholder_txt = (
            "e.g., Best wireless mic under 1500 OR Baby jacket under 600..."
            if "Best Product" in search_mode
            else "Amazon ya Flipkart product link yahan paste karein (https://...)"
        )
        q_in = st.text_input("Search ya Link", placeholder=placeholder_txt, label_visibility="collapsed")

        if st.button("🚀 AI Se Analyze & Best Deals Nikalein", type="primary", use_container_width=True):
            key = get_api_key()
            if not key:
                st.error("⚠️ GEMINI_API_KEY missing hai! Admin Panel mein set karein.")
            elif not q_in.strip():
                st.warning("Kripya apni zaroorat ya product link likhein.")
            else:
                with st.spinner("🤖 AI top products aur match scores analyze kar raha hai..."):
                    try:
                        st.session_state.ai_res = analyze_query(q_in, search_mode, key)
                        st.session_state.last_q = q_in
                        st.session_state.unlocked = False
                    except Exception as e:
                        st.error(f"AI Busy: {e}")

        # AI SEARCH RESULTS (IF SEARCHED)
        if st.session_state.ai_res:
            res = st.session_state.ai_res
            st.markdown(f'<div class="verdict-panel"><b>🤖 AI Expert Verdict:</b> {res.get("verdict", "")}</div>', unsafe_allow_html=True)
            prods = res.get("products", [])
            if prods:
                p_cols = st.columns(len(prods))
                for i, p in enumerate(prods):
                    ms = min(99, max(68, int(p.get("match_score", 92))))
                    with p_cols[i]:
                        st.markdown(
                            f"""
                            <div class="ai-card">
                                <span class="badge-v">#{i+1} {p.get("badge_tag","TOP PICK")}</span>
                                <span class="badge-m">⚡ {ms}% Match</span>
                                <div style="color:#f8fafc;font-size:16px;font-weight:700;margin:8px 0 4px 0;">{p.get("name","")}</div>
                                <div style="font-size:12px;color:#94a3b8;">🏪 {p.get("store","Amazon")} • 🎯 {p.get("best_for","")}</div>
                                <div class="bar-bg"><div class="bar-fill" style="width:{ms}%;"></div></div>
                                <div class="box-pro">✅ <b>Pros:</b> {p.get("pros","")}</div>
                                <div class="box-con">⚠️ <b>Cons:</b> {p.get("cons","")}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

            if not st.session_state.unlocked:
                st.markdown('<div class="gate-box"><b>🔒 Direct Deal Links & Price-Drop Alert Unlock Karein</b><br><span style="font-size:13px;color:#cbd5e1;">Verified store buttons kholne aur price girne par alert paane ke liye apna contact darj karein:</span></div>', unsafe_allow_html=True)
                with st.form("lead_form"):
                    c1, c2, c3 = st.columns([1, 2, 1])
                    ch = c1.selectbox("Channel", ["WhatsApp", "Email", "Telegram"])
                    ct = c2.text_input("Number / Email / Username", placeholder="+919876543210 ya name@gmail.com")
                    bg = c3.text_input("Target Budget", placeholder="Under 600")
                    ok_c = st.checkbox("Main direct buying links aur price-drop alerts paane ki anumati deta/deti hoon.")
                    if st.form_submit_button("🔓 Unlock Verified Deals & Activate Alert", type="primary", use_container_width=True):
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

        # ALWAYS-ON VISUAL DEAL SHOWROOM (SO LEFT SIDE NEVER LOOKS EMPTY)
        st.subheader("🔥 Today's AI-Curated Deals Showroom")
        cat_choice = st.radio(
            "Category Filter",
            ["All", "Gadgets", "Fashion", "Home"],
            horizontal=True,
            label_visibility="collapsed",
        )
        with duckdb.connect(DB_PATH) as con:
            if cat_choice == "All":
                show_items = con.execute("SELECT id, badge, title, highlight, store, image_url, product_or_url FROM sidebar_ads ORDER BY id DESC").fetchall()
            else:
                show_items = con.execute(
                    "SELECT id, badge, title, highlight, store, image_url, product_or_url FROM sidebar_ads WHERE LOWER(category) = ? ORDER BY id DESC",
                    [cat_choice.lower()],
                ).fetchall()

        if show_items:
            for row_start in range(0, len(show_items), 2):
                grid_cols = st.columns(2, gap="medium")
                for col_i in range(2):
                    if row_start + col_i < len(show_items):
                        sid, sbadge, stitle, sdesc, sstore, simg, slink = show_items[row_start + col_i]
                        with grid_cols[col_i]:
                            render_pic_card(
                                sbadge,
                                sstore,
                                stitle,
                                sdesc,
                                simg,
                                make_aff_link(slink, sstore, profile, 0),
                                f"showroom_{sid}_{cat_choice}",
                            )

        st.divider()
        st.caption("**Affiliate Disclosure:** As an Amazon Associate, I earn from qualifying purchases. Is page par maujood kuch links affiliate links hain.")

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

        t_crm, t_ads, t_off, t_cfg, t_tg = st.tabs(["👥 Leads", "📢 Picture Ads & Showroom", "💎 Offers", "⚙️ Settings", "🎬 Promo & Telegram"])

        with t_crm:
            st.dataframe(leads_df, use_container_width=True)
            if not leads_df.empty:
                st.download_button("📥 Download CSV", leads_df.to_csv(index=False).encode("utf-8"), "leads.csv", "text/csv", use_container_width=True)

        with t_ads:
            st.write("Naya Product Photo ke saath add karein (yeh Showroom aur 20s Rotating Side Ads dono mein dikhega):")
            with st.form("add_ad"):
                acat = st.selectbox("Category", ["Gadgets", "Fashion", "Home"])
                ab = st.text_input("Badge", value="🔥 HOT DEAL")
                at = st.text_input("Product Title", placeholder="e.g., Kids Winter Jacket")
                ah = st.text_input("Short Highlight", placeholder="e.g., Warm fleece, lightweight & washable")
                ast_s = st.selectbox("Store", ["Amazon", "Flipkart", "Official Partner"])
                a_img_url = st.text_input("Product Image URL (Optional)", placeholder="https://...")
                a_img_file = st.file_uploader("OR Upload Product Photo (JPG/PNG)", type=["jpg", "jpeg", "png", "webp"])
                au = st.text_input("Product Search Keyword OR Direct Product URL", placeholder="e.g., Kids winter jacket OR https://www.amazon.in/dp/...")
                if st.form_submit_button("➕ Add Picture Product", type="primary", use_container_width=True):
                    if at.strip() and au.strip():
                        final_pic = a_img_url.strip()
                        if a_img_file is not None:
                            b64 = base64.b64encode(a_img_file.getvalue()).decode("utf-8")
                            final_pic = f"data:{a_img_file.type};base64,{b64}"
                        with duckdb.connect(DB_PATH) as con:
                            con.execute(
                                "INSERT INTO sidebar_ads (category, badge, title, highlight, store, image_url, product_or_url) VALUES (?,?,?,?,?,?,?)",
                                [acat, ab, at.strip(), ah.strip(), ast_s, final_pic, au.strip()],
                            )
                        st.success("✅ Picture Product add ho gaya!")
                        st.rerun()
            with duckdb.connect(DB_PATH) as con:
                adf = con.execute("SELECT id, category, badge, title, store FROM sidebar_ads ORDER BY id DESC").df()
            st.dataframe(adf, use_container_width=True)
            if not adf.empty:
                did = st.number_input("Delete ID", min_value=1, step=1)
                if st.button("🗑️ Delete Item"):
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
