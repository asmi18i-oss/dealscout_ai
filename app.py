import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime
from urllib.parse import quote, urlparse, urlunparse

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from google import genai
from google.genai import types

# ==========================================
# 1. PAGE CONFIG & ENTERPRISE SAAS THEME
# ==========================================
st.set_page_config(
    page_title="DealScout AI Pro | Smart Shopping & Affiliate SaaS",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DB_PATH = "dealscout_pro_v3.duckdb"
MODEL_CANDIDATES = [
    "gemini-3.8-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]


def inject_saas_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', sans-serif;
        }

        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}

        /* Glassmorphic Hero Header */
        .hero-box {
            background: radial-gradient(circle at top right, #1e1b4b 0%, #0f172a 55%, #022c22 100%);
            border: 1px solid rgba(99, 102, 241, 0.4);
            border-radius: 20px;
            padding: 30px 26px;
            margin-bottom: 22px;
            box-shadow: 0 16px 40px rgba(0, 0, 0, 0.35);
        }
        .hero-pill {
            display: inline-block;
            background: rgba(16, 185, 129, 0.16);
            color: #34d399;
            border: 1px solid rgba(52, 211, 153, 0.45);
            padding: 4px 13px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.7px;
            text-transform: uppercase;
            margin-bottom: 12px;
        }
        .hero-h1 {
            color: #f8fafc;
            font-size: 32px;
            font-weight: 800;
            line-height: 1.18;
            margin: 0 0 10px 0;
        }
        .hero-p {
            color: #cbd5e1;
            font-size: 15px;
            line-height: 1.55;
            margin: 0 0 16px 0;
        }
        .feature-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
        }
        .feature-chip {
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.12);
            color: #e2e8f0;
            padding: 5px 12px;
            border-radius: 8px;
            font-size: 12px;
            font-weight: 600;
        }

        /* AI Verdict Banner */
        .verdict-panel {
            background: linear-gradient(90deg, rgba(79, 70, 229, 0.16) 0%, rgba(16, 185, 129, 0.12) 100%);
            border: 1px solid rgba(99, 102, 241, 0.35);
            border-left: 5px solid #6366f1;
            border-radius: 14px;
            padding: 18px 20px;
            margin: 16px 0 22px 0;
        }
        .verdict-head {
            color: #a5b4fc;
            font-size: 12px;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            margin-bottom: 6px;
        }

        /* Pro Product Card */
        .pro-card {
            background: linear-gradient(180deg, rgba(30, 41, 59, 0.78) 0%, rgba(15, 23, 42, 0.88) 100%);
            border: 1px solid rgba(148, 163, 184, 0.24);
            border-radius: 18px;
            padding: 20px;
            margin-bottom: 16px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
        }
        .card-header-flex {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 6px;
            margin-bottom: 10px;
            flex-wrap: wrap;
        }
        .badge-verdict {
            background: linear-gradient(90deg, #4f46e5, #7c3aed);
            color: #ffffff;
            font-size: 11px;
            font-weight: 700;
            padding: 4px 10px;
            border-radius: 6px;
            text-transform: uppercase;
        }
        .badge-match {
            background: rgba(16, 185, 129, 0.18);
            color: #34d399;
            border: 1px solid rgba(52, 211, 153, 0.4);
            font-size: 11px;
            font-weight: 700;
            padding: 4px 10px;
            border-radius: 6px;
        }
        .card-prod-name {
            color: #f8fafc;
            font-size: 18px;
            font-weight: 700;
            line-height: 1.35;
            margin: 6px 0 6px 0;
        }
        .card-store-sub {
            font-size: 12px;
            color: #94a3b8;
            margin-bottom: 12px;
        }
        .box-pro {
            background: rgba(16, 185, 129, 0.12);
            border-left: 3px solid #10b981;
            padding: 9px 11px;
            border-radius: 8px;
            font-size: 13px;
            margin-bottom: 8px;
        }
        .box-con {
            background: rgba(245, 158, 11, 0.12);
            border-left: 3px solid #f59e0b;
            padding: 9px 11px;
            border-radius: 8px;
            font-size: 13px;
        }

        /* Lead Unlock Gate */
        .gate-box {
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.16), rgba(79, 70, 229, 0.18));
            border: 1px solid rgba(52, 211, 153, 0.45);
            border-radius: 16px;
            padding: 20px;
            margin-bottom: 16px;
        }

        /* Admin Metric Card */
        .metric-tile {
            background: rgba(30, 41, 59, 0.72);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 14px;
            padding: 16px;
            text-align: center;
            margin-bottom: 12px;
        }
        .metric-val {
            font-size: 26px;
            font-weight: 800;
            color: #34d399;
            line-height: 1.1;
        }
        .metric-lbl {
            font-size: 11px;
            color: #94a3b8;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            margin-top: 4px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==========================================
# 2. SECRETS & DUCKDB PERSISTENCE LAYER
# ==========================================
def get_secret(key: str, default: str = "") -> str:
    try:
        if key in st.secrets and str(st.secrets[key]).strip():
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    env_val = os.environ.get(key, "").strip()
    return env_val if env_val else default


def init_db():
    with duckdb.connect(DB_PATH) as con:
        con.execute("CREATE SEQUENCE IF NOT EXISTS seq_leads START 1;")
        con.execute("CREATE SEQUENCE IF NOT EXISTS seq_offers START 1;")

        con.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key VARCHAR PRIMARY KEY,
                value VARCHAR
            );
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_leads'),
                creator_slug VARCHAR DEFAULT 'main',
                contact VARCHAR,
                contact_type VARCHAR,
                target_budget VARCHAR,
                query VARCHAR,
                category VARCHAR,
                consent BOOLEAN,
                created_at TIMESTAMP
            );
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS hybrid_offers (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_offers'),
                keyword_tag VARCHAR,
                title VARCHAR,
                platform VARCHAR,
                commission_note VARCHAR,
                affiliate_url VARCHAR
            );
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS creators (
                slug VARCHAR PRIMARY KEY,
                display_name VARCHAR,
                amazon_tag VARCHAR,
                cuelinks_id VARCHAR,
                created_at TIMESTAMP
            );
        """)

        defaults = {
            "brand_name": get_secret("BRAND_NAME", "DealScout AI"),
            "amazon_tag": get_secret("AMAZON_TAG", "yourtag-21"),
            "cuelinks_id": get_secret("CUELINKS_ID", "123456"),
            "admin_password": get_secret("ADMIN_PASSWORD", "admin123"),
            "telegram_bot_token": get_secret("TELEGRAM_BOT_TOKEN", ""),
            "telegram_chat_id": get_secret("TELEGRAM_CHAT_ID", ""),
            "razorpay_link": get_secret("RAZORPAY_LINK", ""),
        }
        for k, v in defaults.items():
            con.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", [k, v])

        # Override from Streamlit Cloud Secrets if provided
        secret_map = {
            "BRAND_NAME": "brand_name",
            "AMAZON_TAG": "amazon_tag",
            "CUELINKS_ID": "cuelinks_id",
            "ADMIN_PASSWORD": "admin_password",
            "TELEGRAM_BOT_TOKEN": "telegram_bot_token",
            "TELEGRAM_CHAT_ID": "telegram_chat_id",
            "RAZORPAY_LINK": "razorpay_link",
        }
        for s_key, db_key in secret_map.items():
            val = get_secret(s_key, "")
            if val:
                con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", [db_key, val])

        if con.execute("SELECT COUNT(*) FROM hybrid_offers").fetchone()[0] == 0:
            samples = [
                (
                    "video,edit,reels,youtube,ai,creator",
                    "AI Video & Reels Auto-Editor Pro (Free Trial)",
                    "PartnerStack SaaS",
                    "30% Recurring Commission",
                    "https://example.com/ai-video-tool?ref=yourid",
                ),
                (
                    "hosting,website,blog,wordpress,domain,saas",
                    "High-Speed Cloud Web Hosting + Free Domain",
                    "Impact Partner",
                    "40% Commission per Sale",
                    "https://example.com/cloud-hosting?ref=yourid",
                ),
                (
                    "credit card,cashback,finance,bank,shopping,loan",
                    "Lifetime Free Online Shopping Cashback Credit Card",
                    "Cuelinks Finance",
                    "₹1,200 Flat Payout per Approval",
                    "https://example.com/cashback-card?ref=yourid",
                ),
            ]
            con.executemany(
                """
                INSERT INTO hybrid_offers (keyword_tag, title, platform, commission_note, affiliate_url)
                VALUES (?, ?, ?, ?, ?)
                """,
                samples,
            )


def get_settings() -> dict:
    with duckdb.connect(DB_PATH) as con:
        rows = con.execute("SELECT key, value FROM settings").fetchall()
        return {r[0]: r[1] for r in rows}


def update_setting(key: str, value: str):
    with duckdb.connect(DB_PATH) as con:
        con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", [key, value.strip()])


def get_active_creator_profile(base_settings: dict) -> dict:
    # Check URL query parameter ?creator=slug for Multi-User SaaS Storefront
    creator_slug = st.query_params.get("creator", "main").strip().lower()
    if creator_slug and creator_slug != "main":
        with duckdb.connect(DB_PATH) as con:
            row = con.execute(
                "SELECT slug, display_name, amazon_tag, cuelinks_id FROM creators WHERE slug = ?",
                [creator_slug],
            ).fetchone()
            if row:
                return {
                    "slug": row[0],
                    "brand_name": f"{row[1]} × {base_settings.get('brand_name', 'DealScout AI')}",
                    "amazon_tag": row[2] or base_settings.get("amazon_tag", "yourtag-21"),
                    "cuelinks_id": row[3] or base_settings.get("cuelinks_id", "123456"),
                }
    return {
        "slug": "main",
        "brand_name": base_settings.get("brand_name", "DealScout AI"),
        "amazon_tag": base_settings.get("amazon_tag", "yourtag-21"),
        "cuelinks_id": base_settings.get("cuelinks_id", "123456"),
    }


def save_lead(
    creator_slug: str,
    contact: str,
    contact_type: str,
    target_budget: str,
    query: str,
    category: str,
    consent: bool,
) -> int:
    with duckdb.connect(DB_PATH) as con:
        lead_id = con.execute(
            """
            INSERT INTO leads (creator_slug, contact, contact_type, target_budget, query, category, consent, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            [
                creator_slug,
                contact.strip(),
                contact_type,
                target_budget.strip(),
                query.strip(),
                category,
                consent,
                datetime.now(),
            ],
        ).fetchone()[0]
        return lead_id


def get_matching_hybrid_offers(query: str) -> list:
    q_low = query.lower()
    with duckdb.connect(DB_PATH) as con:
        offers = con.execute(
            "SELECT id, keyword_tag, title, platform, commission_note, affiliate_url FROM hybrid_offers"
        ).fetchall()
    return [o for o in offers if any(t.strip().lower() in q_low for t in o[1].split(",") if t.strip())]


# ==========================================
# 3. UNIVERSAL AFFILIATE LINK ENGINE
# ==========================================
def build_affiliate_link(
    product_or_url: str,
    platform_hint: str,
    profile: dict,
    lead_id: int = 0,
) -> str:
    amazon_tag = profile.get("amazon_tag", "yourtag-21")
    cuelinks_id = profile.get("cuelinks_id", "123456")
    creator_slug = profile.get("slug", "main")
    text = product_or_url.strip()

    if text.startswith("http://") or text.startswith("https://"):
        parsed = urlparse(text)
        domain = parsed.netloc.lower()

        if "amazon." in domain or "amzn." in domain:
            asin_match = re.search(r"/(?:dp|gp/product|aw/d)/([A-Z0-9]{10})", parsed.path)
            if asin_match:
                return f"https://www.amazon.in/dp/{asin_match.group(1)}?tag={amazon_tag}"
            slug = re.sub(r"[^a-zA-Z0-9]+", " ", parsed.path).strip() or "trending deals"
            return f"https://www.amazon.in/s?k={quote(slug)}&tag={amazon_tag}"

        clean_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
        encoded_url = quote(clean_url, safe="")
        return (
            f"https://linksredirect.com/?cid={cuelinks_id}&source=linkkit"
            f"&sub1={creator_slug}_lead_{lead_id}&url={encoded_url}"
        )

    encoded_query = quote(text)
    if platform_hint.lower() == "flipkart":
        fk_search = f"https://www.flipkart.com/search?q={encoded_query}"
        return (
            f"https://linksredirect.com/?cid={cuelinks_id}&source=linkkit"
            f"&sub1={creator_slug}_lead_{lead_id}&url={quote(fk_search, safe='')}"
        )

    return f"https://www.amazon.in/s?k={encoded_query}&tag={amazon_tag}"


# ==========================================
# 4. GEMINI AI ENGINE + TELEGRAM BROADCASTER
# ==========================================
def get_active_api_key() -> str:
    sec = get_secret("GEMINI_API_KEY", "")
    return sec if sec else st.session_state.get("temp_api_key", "").strip()


def sanitize_compliance_text(text: str) -> str:
    # Strip any accidental hardcoded rupee figures (e.g., ₹1,499 or Rs. 999) for Amazon policy safety
    cleaned = re.sub(r"(?:₹|Rs\.?|INR)\s?[\d,]+(?:\.\d+)?", "Best Deal Price", str(text), flags=re.IGNORECASE)
    return cleaned


def clean_json_block(raw_text: str) -> str:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def run_gemini_with_fallback(client: genai.Client, prompt: str, json_mode: bool = False) -> str:
    ordered = list(MODEL_CANDIDATES)
    cached = st.session_state.get("working_gemini_model")
    if cached and cached in ordered:
        ordered.remove(cached)
        ordered.insert(0, cached)

    last_err = None
    for m_name in ordered:
        try:
            cfg = (
                types.GenerateContentConfig(response_mime_type="application/json", temperature=0.35)
                if json_mode
                else types.GenerateContentConfig(temperature=0.6)
            )
            resp = client.models.generate_content(model=m_name, contents=prompt, config=cfg)
            if resp and resp.text:
                st.session_state.working_gemini_model = m_name
                return resp.text
        except Exception as err:
            last_err = err
            continue

    raise RuntimeError(f"AI models unavailable: {last_err}")


def analyze_query_pro(user_query: str, api_key: str) -> dict:
    client = genai.Client(api_key=api_key)
    prompt = f"""
    You are an elite Indian shopping, SaaS software, and personal finance research analyst.
    Analyze this user query or pasted URL: "{user_query}"

    Strict Rules:
    1. Classify into: ECOMMERCE, SOFTWARE_SAAS, or FINANCE.
    2. Write a sharp, honest 2-sentence buying verdict in natural Hinglish.
    3. Recommend exactly 3 best options available in India.
    4. NEVER mention exact prices or currency numbers (no ₹, Rs, or INR figures anywhere).
    5. Provide realistic comparison scores from 70 to 99 for value_score, quality_score, and match_score.
    6. Assign a short badge_tag like "BEST OVERALL", "VALUE KING", or "TOP RATED".
    7. For ECOMMERCE set store to "Amazon" or "Flipkart". For SOFTWARE_SAAS or FINANCE set store to "Official Partner".

    Return ONLY valid JSON:
    {{
        "category": "ECOMMERCE | SOFTWARE_SAAS | FINANCE",
        "verdict": "2-sentence Hinglish buying advice",
        "products": [
            {{
                "name": "Exact searchable product or tool name",
                "store": "Amazon or Flipkart or Official Partner",
                "badge_tag": "BEST OVERALL",
                "match_score": 96,
                "value_score": 92,
                "quality_score": 90,
                "best_for": "Ideal buyer type",
                "pros": "Main strength",
                "cons": "Main limitation"
            }}
        ]
    }}
    """
    raw = run_gemini_with_fallback(client, prompt, json_mode=True)
    data = json.loads(clean_json_block(raw))
    data["verdict"] = sanitize_compliance_text(data.get("verdict", ""))
    for p in data.get("products", []):
        p["name"] = sanitize_compliance_text(p.get("name", "Recommended Pick"))
        p["pros"] = sanitize_compliance_text(p.get("pros", ""))
        p["cons"] = sanitize_compliance_text(p.get("cons", ""))
    return data


def generate_promo_pack(topic: str, app_url: str, api_key: str) -> dict:
    client = genai.Client(api_key=api_key)
    prompt = f"""
    Create viral marketing copy in Hinglish for: "{topic}".
    App Link to promote: "{app_url}"
    Never write static prices (use 'Check Latest Price').

    Return valid JSON:
    {{
        "reels_script": "30-second 9:16 Reels/Shorts script with hook, body, and CTA to link in bio/pinned comment",
        "telegram_post": "Ready-to-publish Telegram channel post with emojis and clear CTA link"
    }}
    """
    raw = run_gemini_with_fallback(client, prompt, json_mode=True)
    return json.loads(clean_json_block(raw))


def send_telegram_broadcast(bot_token: str, chat_id: str, message_text: str) -> tuple[bool, str]:
    if not bot_token or not chat_id:
        return False, "Telegram Bot Token ya Chat ID missing hai."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = urllib.parse.urlencode({"chat_id": chat_id, "text": message_text}).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                return True, "Telegram Channel par post publish ho gayi!"
            return False, f"Telegram HTTP Status: {resp.status}"
    except Exception as exc:
        return False, f"Telegram Error: {exc}"


def render_comparison_chart(products: list):
    names = [p.get("name", "Item")[:22] for p in products]
    match_scores = [int(p.get("match_score", 88)) for p in products]
    value_scores = [int(p.get("value_score", 85)) for p in products]
    quality_scores = [int(p.get("quality_score", 87)) for p in products]

    fig = go.Figure(
        data=[
            go.Bar(name="AI Match %", x=names, y=match_scores, marker_color="#6366f1"),
            go.Bar(name="Value Score", x=names, y=value_scores, marker_color="#10b981"),
            go.Bar(name="Quality Score", x=names, y=quality_scores, marker_color="#f59e0b"),
        ]
    )
    fig.update_layout(
        barmode="group",
        title="📊 AI Product Score Comparison",
        yaxis=dict(range=[50, 100], title="Score (Out of 100)"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0"),
        height=310,
        margin=dict(l=20, r=20, t=45, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True)


# ==========================================
# 5. INITIALIZE APP & STATE
# ==========================================
inject_saas_css()
init_db()
settings = get_settings()
active_profile = get_active_creator_profile(settings)

state_defaults = {
    "ai_result": None,
    "last_query": "",
    "unlocked": False,
    "current_lead_id": 0,
    "search_count": 0,
    "admin_logged_in": False,
    "working_gemini_model": MODEL_CANDIDATES[0],
    "generated_promo": None,
}
for k, v in state_defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ==========================================
# 6. MAIN TABS
# ==========================================
tab_finder, tab_creator, tab_admin = st.tabs(
    ["⚡ AI Deal Finder", "🚀 Creator SaaS Mode", "🔐 Admin Control Center"]
)

# ------------------------------------------
# TAB 1: PUBLIC SHOPPING ASSISTANT & BRIDGE
# ------------------------------------------
with tab_finder:
    st.markdown(
        f"""
        <div class="hero-box">
            <div class="hero-pill">⚡ {active_profile['brand_name']} • Smart Deal Intelligence</div>
            <h1 class="hero-h1">Kharidne Se Pehle AI Se Sahi Salah Lein</h1>
            <p class="hero-p">
                Apni zaroorat aur budget likhein, ya kisi bhi Amazon/Flipkart product ka link paste karein.
                AI 5 second mein unbiased pros/cons, match score aur verified deal links nikal kar dega.
            </p>
            <div class="feature-strip">
                <span class="feature-chip">🎯 AI Match Scoring</span>
                <span class="feature-chip">🔔 Instant Price-Drop Alerts</span>
                <span class="feature-chip">🛡️ Policy-Safe Store Links</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    q1, q2, q3 = st.columns(3)
    if q1.button("🧥 Baby winter jacket under 600", use_container_width=True):
        st.session_state.prefill_q = "Best warm baby winter jacket under 600 in India"
    if q2.button("🎬 AI video editor for Reels", use_container_width=True):
        st.session_state.prefill_q = "Best AI video editing software for YouTube and Reels"
    if q3.button("💳 Best cashback credit card", use_container_width=True):
        st.session_state.prefill_q = "Best lifetime free cashback credit card for online shopping"

    user_query = st.text_input(
        "Aap kya dhoondh rahe hain? (Product naam, budget, ya direct link paste karein)",
        value=st.session_state.get("prefill_q", ""),
        placeholder="e.g., Wireless mic for YouTube under 1500 OR https://www.amazon.in/dp/...",
    )

    if st.button("🔍 AI Se Best Options Compare Karein", type="primary", use_container_width=True):
        api_key = get_active_api_key()
        if not api_key:
            st.error("⚠️ GEMINI_API_KEY missing hai! 'Admin Control Center' mein jakar key set karein.")
        elif not user_query.strip():
            st.warning("Kripya apni zaroorat ya product link likhein.")
        elif st.session_state.search_count >= 20:
            st.warning("Session limit poori ho gayi hai. Nayi search ke liye page refresh karein.")
        else:
            with st.spinner("🤖 AI top products aur value scores analyze kar raha hai..."):
                try:
                    result = analyze_query_pro(user_query, api_key)
                    st.session_state.ai_result = result
                    st.session_state.last_query = user_query
                    st.session_state.unlocked = False
                    st.session_state.search_count += 1
                except Exception as exc:
                    st.error(f"AI Service Busy: {exc}")

    if st.session_state.ai_result:
        res = st.session_state.ai_result
        st.markdown(
            f"""
            <div class="verdict-panel">
                <div class="verdict-head">🤖 AI Expert Buying Verdict</div>
                <div style="font-size:15px; line-height:1.55;">{res.get('verdict', '')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        products = res.get("products", [])
        if products:
            cols = st.columns(len(products))
            for idx, prod in enumerate(products):
                with cols[idx]:
                    st.markdown(
                        f"""
                        <div class="pro-card">
                            <div class="card-header-flex">
                                <span class="badge-verdict">#{idx + 1} {prod.get('badge_tag', 'TOP PICK')}</span>
                                <span class="badge-match">⚡ {prod.get('match_score', 92)}% AI Match</span>
                            </div>
                            <div class="card-prod-name">{prod.get('name', 'Recommended Option')}</div>
                            <div class="card-store-sub">🏪 Store: <b>{prod.get('store', 'Verified Store')}</b> • 🎯 {prod.get('best_for', 'Best Choice')}</div>
                            <div class="box-pro">✅ <b>Pros:</b> {prod.get('pros', '')}</div>
                            <div class="box-con">⚠️ <b>Cons:</b> {prod.get('cons', '')}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            with st.expander("📊 Visual Score Comparison Chart Dekhein", expanded=False):
                render_comparison_chart(products)

        st.divider()

        # Lead Capture Gate vs. Unlocked Bridge Page
        if not st.session_state.unlocked:
            st.markdown(
                """
                <div class="gate-box">
                    <h3 style="margin:0 0 6px 0;">🔒 Direct Deal Links & Price-Drop Alert Unlock Karein</h3>
                    <p style="margin:0; font-size:14px; color:#cbd5e1;">
                        Verified store buttons kholne aur aapke target budget mein price girte hi alert paane ke liye
                        apna contact darj karein:
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.form("pro_lead_form"):
                f1, f2, f3 = st.columns([1, 2, 1])
                c_type = f1.selectbox("Alert Channel", ["WhatsApp", "Email", "Telegram"])
                c_val = f2.text_input("Number / Email / Username", placeholder="e.g., +919876543210 ya name@gmail.com")
                t_budget = f3.text_input("Target Alert Budget (Optional)", placeholder="e.g., Under 500")
                consent = st.checkbox(
                    "Main is search ke direct buying links aur future price-drop alerts paane ki anumati deta/deti hoon."
                )
                submit_lead = st.form_submit_button(
                    "🔓 Unlock Verified Deals & Activate Alert",
                    type="primary",
                    use_container_width=True,
                )

                if submit_lead:
                    if not c_val.strip():
                        st.error("Kripya apna Email ya contact number likhein.")
                    elif not consent:
                        st.error("Aage badhne ke liye consent checkbox par tick karein.")
                    else:
                        lead_id = save_lead(
                            creator_slug=active_profile["slug"],
                            contact=c_val,
                            contact_type=c_type,
                            target_budget=t_budget,
                            query=st.session_state.last_query,
                            category=res.get("category", "ECOMMERCE"),
                            consent=consent,
                        )
                        st.session_state.current_lead_id = lead_id
                        st.session_state.unlocked = True
                        st.rerun()
        else:
            st.success("✅ Alert Activated! Neeche diye gaye verified buttons se latest price check karein:")

            if st.session_state.last_query.strip().startswith("http"):
                direct_aff = build_affiliate_link(
                    st.session_state.last_query,
                    "Amazon",
                    active_profile,
                    st.session_state.current_lead_id,
                )
                st.link_button(
                    "🎯 Check Latest Price for Your Pasted Link",
                    direct_aff,
                    type="primary",
                    use_container_width=True,
                )

            if products:
                b_cols = st.columns(len(products))
                for idx, prod in enumerate(products):
                    with b_cols[idx]:
                        aff_link = build_affiliate_link(
                            prod.get("name", ""),
                            prod.get("store", "Amazon"),
                            active_profile,
                            st.session_state.current_lead_id,
                        )
                        label_name = prod.get("name", "Deal")[:26]
                        st.link_button(
                            f"🛒 Check Latest Price: {label_name}",
                            aff_link,
                            use_container_width=True,
                        )

            hybrid_matches = get_matching_hybrid_offers(st.session_state.last_query)
            if hybrid_matches:
                st.markdown("#### ⭐ Recommended High-Value Partner Offers")
                for offer in hybrid_matches:
                    sep = "&" if "?" in offer[5] else "?"
                    tracked_url = f"{offer[5]}{sep}sub1={active_profile['slug']}_lead_{st.session_state.current_lead_id}"
                    st.link_button(f"🚀 {offer[2]} ({offer[3]})", tracked_url, use_container_width=True)

    st.divider()
    st.caption(
        "**Affiliate Disclosure:** As an Amazon Associate, I earn from qualifying purchases. "
        "Is page par maujood kuch links affiliate links hain—inke zariye kharidari karne par aapko koi extra charge nahi lagta."
    )


# ------------------------------------------
# TAB 2: MULTI-USER CREATOR SAAS ONBOARDING
# ------------------------------------------
with tab_creator:
    st.subheader("🚀 Apna Khud Ka AI Shopping Assistant Page Banayein (Free for Creators)")
    st.write(
        "Agar aap YouTuber, Instagram Creator, ya Telegram Admin hain, toh apna **Amazon Associate Tag** aur "
        "**Cuelinks ID** daal kar apna personal AI Deal Finder link banayein."
    )

    with st.form("creator_signup_form"):
        cr_name = st.text_input("Aapka Brand / Channel Name", placeholder="e.g., TechWithRahul")
        cr_slug = st.text_input("Unique Page Username (bina space ke)", placeholder="e.g., rahul")
        cr_amz = st.text_input("Aapka Amazon Associate Tag (Optional)", placeholder="e.g., rahul-21")
        cr_cue = st.text_input("Aapka Cuelinks / EarnKaro ID (Optional)", placeholder="e.g., 789456")
        create_btn = st.form_submit_button("✨ Mera AI Storefront Link Banayein", type="primary", use_container_width=True)

        if create_btn:
            clean_slug = re.sub(r"[^a-z0-9_-]", "", cr_slug.strip().lower())
            if not cr_name.strip() or not clean_slug or clean_slug == "main":
                st.error("Kripya valid Channel Name aur unique username darj karein.")
            else:
                with duckdb.connect(DB_PATH) as con:
                    con.execute(
                        """
                        INSERT OR REPLACE INTO creators (slug, display_name, amazon_tag, cuelinks_id, created_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        [clean_slug, cr_name.strip(), cr_amz.strip(), cr_cue.strip(), datetime.now()],
                    )
                st.success(f"✅ Aapka Creator Storefront taiyar hai! URL mein `?creator={clean_slug}` lagakar share karein.")
                st.code(f"?creator={clean_slug}")

    if settings.get("razorpay_link"):
        st.info("💎 **Pro SaaS Plan:** Custom domain aur unlimited lead exports ke liye Pro upgrade karein.")
        st.link_button("⚡ Upgrade to DealScout Pro", settings["razorpay_link"])


# ------------------------------------------
# TAB 3: ADMIN CONTROL CENTER
# ------------------------------------------
with tab_admin:
    st.subheader("🔐 Admin & SaaS Control Center")

    if not st.session_state.admin_logged_in:
        st.info("💡 Default Admin Password: **`admin123`** (ya Streamlit Secrets mein set kiya gaya `ADMIN_PASSWORD`).")
        with st.form("admin_login_box"):
            pwd_in = st.text_input("Admin Password", type="password")
            if st.form_submit_button("🔓 Login to Control Center", type="primary", use_container_width=True):
                valid_pwds = {settings.get("admin_password", "admin123"), get_secret("ADMIN_PASSWORD", "admin123")}
                if pwd_in in valid_pwds:
                    st.session_state.admin_logged_in = True
                    st.rerun()
                else:
                    st.error("❌ Galat password!")
    else:
        top1, top2 = st.columns([3, 1])
        top1.caption(f"🟢 Active Engine: **`{st.session_state.working_gemini_model}`** | Storefront: **`{active_profile['slug']}`**")
        if top2.button("🚪 Logout", use_container_width=True):
            st.session_state.admin_logged_in = False
            st.rerun()

        with duckdb.connect(DB_PATH) as con:
            leads_df = con.execute("SELECT * FROM leads ORDER BY created_at DESC").df()
            creators_count = con.execute("SELECT COUNT(*) FROM creators").fetchone()[0]

        total_leads = len(leads_df)
        ecom_cnt = int((leads_df["category"] == "ECOMMERCE").sum()) if total_leads > 0 else 0
        hybrid_cnt = total_leads - ecom_cnt

        m1, m2, m3, m4 = st.columns(4)
        m1.markdown(f'<div class="metric-tile"><div class="metric-val">{total_leads}</div><div class="metric-lbl">Total Leads</div></div>', unsafe_allow_html=True)
        m2.markdown(f'<div class="metric-tile"><div class="metric-val">{ecom_cnt}</div><div class="metric-lbl">E-Commerce</div></div>', unsafe_allow_html=True)
        m3.markdown(f'<div class="metric-tile"><div class="metric-val">{hybrid_cnt}</div><div class="metric-lbl">SaaS / Finance</div></div>', unsafe_allow_html=True)
        m4.markdown(f'<div class="metric-tile"><div class="metric-val">{creators_count}</div><div class="metric-lbl">SaaS Creators</div></div>', unsafe_allow_html=True)

        adm_crm, adm_cfg, adm_off, adm_promo = st.tabs(
            ["👥 Leads & Analytics", "⚙️ Affiliate, API & Bot", "💎 Hybrid Offers", "📢 Reels & Telegram Push"]
        )

        # Sub-Tab 1: Leads CRM & Analytics
        with adm_crm:
            if leads_df.empty:
                st.info("Abhi tak koi lead capture nahi hui hai. AI Deal Finder par ek test search karke unlock karein.")
            else:
                ch_counts = leads_df["contact_type"].value_counts()
                fig_ch = go.Figure(
                    data=[go.Pie(labels=ch_counts.index, values=ch_counts.values, hole=0.45)]
                )
                fig_ch.update_layout(
                    title="Leads by Channel (WhatsApp / Email / Telegram)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#e2e8f0"),
                    height=260,
                    margin=dict(l=10, r=10, t=40, b=10),
                )
                st.plotly_chart(fig_ch, use_container_width=True)

                st.dataframe(leads_df, use_container_width=True)
                csv_out = leads_df.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "📥 Download Leads CSV",
                    data=csv_out,
                    file_name=f"dealscout_leads_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    type="primary",
                    use_container_width=True,
                )

        # Sub-Tab 2: Settings & Telegram Bot Config
        with adm_cfg:
            with st.form("pro_settings_form"):
                s_brand = st.text_input("App Brand Name", value=settings.get("brand_name", "DealScout AI"))
                s_amz = st.text_input("Amazon India Associate Tag", value=settings.get("amazon_tag", ""))
                s_cue = st.text_input("Cuelinks / EarnKaro ID", value=settings.get("cuelinks_id", ""))
                s_tg_tok = st.text_input("Telegram Bot Token (Optional - Auto Post ke liye)", value=settings.get("telegram_bot_token", ""), type="password")
                s_tg_id = st.text_input("Telegram Channel Chat ID (e.g., @yourchannel)", value=settings.get("telegram_chat_id", ""))
                s_rzp = st.text_input("Razorpay Payment Link (Optional - Pro Plan ke liye)", value=settings.get("razorpay_link", ""))
                s_pwd = st.text_input("Admin Password", value=settings.get("admin_password", ""), type="password")
                s_gem = st.text_input("Gemini API Key (Optional if in Secrets)", value=st.session_state.get("temp_api_key", ""), type="password")

                if st.form_submit_button("💾 Save All Settings", type="primary", use_container_width=True):
                    update_setting("brand_name", s_brand)
                    update_setting("amazon_tag", s_amz)
                    update_setting("cuelinks_id", s_cue)
                    update_setting("telegram_bot_token", s_tg_tok)
                    update_setting("telegram_chat_id", s_tg_id)
                    update_setting("razorpay_link", s_rzp)
                    update_setting("admin_password", s_pwd)
                    if s_gem.strip():
                        st.session_state.temp_api_key = s_gem.strip()
                    st.success("✅ Saari settings save ho gayi hain!")
                    st.rerun()

            if st.button("🩺 Run System Health Diagnostic", use_container_width=True):
                k = get_active_api_key()
                if not k:
                    st.error("❌ GEMINI_API_KEY missing hai.")
                else:
                    try:
                        c = genai.Client(api_key=k)
                        ans = run_gemini_with_fallback(c, "Reply with OK.", json_mode=False)
                        st.success(f"✅ System Healthy! Active Model: `{st.session_state.working_gemini_model}` ({ans.strip()})")
                    except Exception as e:
                        st.error(f"❌ Diagnostic Error: {e}")

        # Sub-Tab 3: Manage Hybrid Offers
        with adm_off:
            with st.form("add_hybrid_offer"):
                o_tags = st.text_input("Trigger Keywords (comma separated)", placeholder="e.g., hosting, website, blog")
                o_title = st.text_input("Offer Title", placeholder="e.g., Hostinger Cloud Plan")
                o_plat = st.text_input("Network / Platform", placeholder="e.g., Impact / PartnerStack")
                o_comm = st.text_input("Commission Note", placeholder="e.g., 30% Recurring")
                o_url = st.text_input("Your Affiliate Link", placeholder="https://...")
                if st.form_submit_button("➕ Add Partner Offer", type="primary", use_container_width=True):
                    if o_tags and o_title and o_url:
                        with duckdb.connect(DB_PATH) as con:
                            con.execute(
                                """
                                INSERT INTO hybrid_offers (keyword_tag, title, platform, commission_note, affiliate_url)
                                VALUES (?, ?, ?, ?, ?)
                                """,
                                [o_tags, o_title, o_plat, o_comm, o_url],
                            )
                        st.success("✅ Partner offer add ho gaya!")
                        st.rerun()

            with duckdb.connect(DB_PATH) as con:
                off_df = con.execute("SELECT * FROM hybrid_offers").df()
            st.dataframe(off_df, use_container_width=True)

            if not off_df.empty:
                del_id = st.number_input("Offer ID Delete Karne Ke Liye Daalein", min_value=1, step=1)
                if st.button("🗑️ Delete Selected Offer"):
                    with duckdb.connect(DB_PATH) as con:
                        con.execute("DELETE FROM hybrid_offers WHERE id = ?", [int(del_id)])
                    st.success(f"Offer #{del_id} delete ho gaya.")
                    st.rerun()

        # Sub-Tab 4: AI Content & 1-Click Telegram Broadcast
        with adm_promo:
            p_topic = st.text_input("Product ya Deal Topic likhein:", placeholder="e.g., Best baby winter jackets under 600")
            p_url = st.text_input("Apne App ka URL likhein:", value="https://m32cy6vxezdfrh.streamlit.app")

            if st.button("✨ Generate Reels Script & Telegram Post", type="primary", use_container_width=True):
                k = get_active_api_key()
                if not k:
                    st.error("Pehle Gemini API Key set karein.")
                elif p_topic.strip():
                    with st.spinner("AI viral script aur Telegram post taiyar kar raha hai..."):
                        try:
                            st.session_state.generated_promo = generate_promo_pack(p_topic, p_url, k)
                        except Exception as e:
                            st.error(f"Error: {e}")

            if st.session_state.generated_promo:
                promo = st.session_state.generated_promo
                st.markdown("#### 🎬 9:16 Reels / Shorts Script")
                st.text_area("Copy Reels Script", value=promo.get("reels_script", ""), height=180)

                st.markdown("#### ✈️ Telegram Channel Deal Post")
                tg_edited = st.text_area("Edit or Copy Telegram Post", value=promo.get("telegram_post", ""), height=160)

                if st.button("🚀 Publish Directly to Telegram Channel", type="primary", use_container_width=True):
                    ok, msg = send_telegram_broadcast(
                        settings.get("telegram_bot_token", ""),
                        settings.get("telegram_chat_id", ""),
                        tg_edited,
                    )
                    if ok:
                        st.success(f"✅ {msg}")
                    else:
                        st.warning(f"⚠️ {msg} (Pehle 'Affiliate, API & Bot' tab mein Telegram Bot Token aur Channel ID save karein.)")
