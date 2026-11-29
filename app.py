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

# ==========================================
# 1. PAGE CONFIG & MODERN SAAS STYLING
# ==========================================
st.set_page_config(
    page_title="DealScout AI Pro | Smart Shopping & Deal Intelligence",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DB_PATH = "dealscout_single_v4.duckdb"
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

        /* Hero Banner */
        .hero-box {
            background: radial-gradient(circle at top right, #1e1b4b 0%, #0f172a 58%, #022c22 100%);
            border: 1px solid rgba(99, 102, 241, 0.42);
            border-radius: 18px;
            padding: 24px 22px;
            margin-bottom: 18px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.28);
        }
        .hero-pill {
            display: inline-block;
            background: rgba(16, 185, 129, 0.16);
            color: #34d399;
            border: 1px solid rgba(52, 211, 153, 0.45);
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.7px;
            text-transform: uppercase;
            margin-bottom: 10px;
        }
        .hero-h1 {
            color: #f8fafc;
            font-size: 28px;
            font-weight: 800;
            line-height: 1.2;
            margin: 0 0 8px 0;
        }
        .hero-p {
            color: #cbd5e1;
            font-size: 14px;
            line-height: 1.5;
            margin: 0 0 14px 0;
        }
        .feature-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }
        .feature-chip {
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.12);
            color: #e2e8f0;
            padding: 4px 10px;
            border-radius: 8px;
            font-size: 11px;
            font-weight: 600;
        }

        /* AI Verdict Panel */
        .verdict-panel {
            background: linear-gradient(90deg, rgba(79, 70, 229, 0.16) 0%, rgba(16, 185, 129, 0.12) 100%);
            border: 1px solid rgba(99, 102, 241, 0.35);
            border-left: 5px solid #6366f1;
            border-radius: 14px;
            padding: 15px 18px;
            margin: 14px 0 18px 0;
        }
        .verdict-head {
            color: #a5b4fc;
            font-size: 11px;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            margin-bottom: 5px;
        }

        /* Product Comparison Card */
        .pro-card {
            background: linear-gradient(180deg, rgba(30, 41, 59, 0.82) 0%, rgba(15, 23, 42, 0.92) 100%);
            border: 1px solid rgba(148, 163, 184, 0.24);
            border-radius: 16px;
            padding: 16px;
            margin-bottom: 14px;
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.18);
        }
        .card-header-flex {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 6px;
            margin-bottom: 8px;
            flex-wrap: wrap;
        }
        .badge-verdict {
            background: linear-gradient(90deg, #4f46e5, #7c3aed);
            color: #ffffff;
            font-size: 10px;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 6px;
            text-transform: uppercase;
        }
        .badge-match {
            background: rgba(16, 185, 129, 0.18);
            color: #34d399;
            border: 1px solid rgba(52, 211, 153, 0.4);
            font-size: 10px;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 6px;
        }
        .card-prod-name {
            color: #f8fafc;
            font-size: 16px;
            font-weight: 700;
            line-height: 1.35;
            margin: 6px 0;
        }
        .card-store-sub {
            font-size: 12px;
            color: #94a3b8;
            margin-bottom: 10px;
        }
        .score-bar-wrap {
            background: rgba(15, 23, 42, 0.9);
            border-radius: 999px;
            height: 7px;
            width: 100%;
            margin: 4px 0 10px 0;
            overflow: hidden;
        }
        .score-bar-fill {
            background: linear-gradient(90deg, #6366f1, #10b981);
            height: 100%;
            border-radius: 999px;
        }
        .box-pro {
            background: rgba(16, 185, 129, 0.12);
            border-left: 3px solid #10b981;
            padding: 8px 10px;
            border-radius: 8px;
            font-size: 12.5px;
            margin-bottom: 7px;
        }
        .box-con {
            background: rgba(245, 158, 11, 0.12);
            border-left: 3px solid #f59e0b;
            padding: 8px 10px;
            border-radius: 8px;
            font-size: 12.5px;
        }

        /* Right Sidebar Rotating Ads Listing */
        .ads-panel-header {
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.18), rgba(239, 68, 68, 0.14));
            border: 1px solid rgba(245, 158, 11, 0.4);
            border-radius: 14px;
            padding: 12px 14px;
            margin-bottom: 12px;
        }
        .ads-live-dot {
            display: inline-block;
            width: 8px;
            height: 8px;
            background-color: #10b981;
            border-radius: 50%;
            margin-right: 6px;
        }
        .ad-item-card {
            background: rgba(30, 41, 59, 0.72);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 14px;
            padding: 13px 14px;
            margin-bottom: 8px;
            transition: border-color 0.2s ease;
        }
        .ad-item-card:hover {
            border-color: rgba(99, 102, 241, 0.6);
        }
        .ad-tag-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
        }
        .ad-sponsor-pill {
            background: rgba(245, 158, 11, 0.18);
            color: #fbbf24;
            border: 1px solid rgba(251, 191, 36, 0.35);
            font-size: 10px;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 5px;
            text-transform: uppercase;
        }
        .ad-store-pill {
            color: #94a3b8;
            font-size: 11px;
            font-weight: 600;
        }
        .ad-title {
            color: #f8fafc;
            font-size: 14px;
            font-weight: 700;
            line-height: 1.3;
            margin-bottom: 4px;
        }
        .ad-desc {
            color: #cbd5e1;
            font-size: 12px;
            line-height: 1.4;
        }

        /* Lead Gate */
        .gate-box {
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.16), rgba(79, 70, 229, 0.18));
            border: 1px solid rgba(52, 211, 153, 0.45);
            border-radius: 16px;
            padding: 18px;
            margin-bottom: 14px;
        }

        /* Admin KPI Tiles */
        .metric-tile {
            background: rgba(30, 41, 59, 0.75);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 14px;
            padding: 14px;
            text-align: center;
            margin-bottom: 12px;
        }
        .metric-val {
            font-size: 24px;
            font-weight: 800;
            color: #34d399;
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
        con.execute("CREATE SEQUENCE IF NOT EXISTS seq_ads START 1;")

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
            CREATE TABLE IF NOT EXISTS sidebar_ads (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_ads'),
                badge VARCHAR,
                title VARCHAR,
                highlight VARCHAR,
                store VARCHAR,
                product_or_url VARCHAR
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

        for s_key, db_key in [
            ("BRAND_NAME", "brand_name"),
            ("AMAZON_TAG", "amazon_tag"),
            ("CUELINKS_ID", "cuelinks_id"),
            ("ADMIN_PASSWORD", "admin_password"),
            ("TELEGRAM_BOT_TOKEN", "telegram_bot_token"),
            ("TELEGRAM_CHAT_ID", "telegram_chat_id"),
            ("RAZORPAY_LINK", "razorpay_link"),
        ]:
            val = get_secret(s_key, "")
            if val:
                con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", [db_key, val])

        # Default High-Ticket Hybrid Offers
        if con.execute("SELECT COUNT(*) FROM hybrid_offers").fetchone()[0] == 0:
            con.executemany(
                """
                INSERT INTO hybrid_offers (keyword_tag, title, platform, commission_note, affiliate_url)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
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
                ],
            )

        # Default Rotating Sidebar Product Ads (6 items -> rotates every 20s)
        if con.execute("SELECT COUNT(*) FROM sidebar_ads").fetchone()[0] == 0:
            con.executemany(
                """
                INSERT INTO sidebar_ads (badge, title, highlight, store, product_or_url)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        "🔥 TRENDING",
                        "Kids & Baby Winter Hooded Jacket",
                        "Soft fleece lining, lightweight & windproof comfort for winter.",
                        "Amazon",
                        "Baby winter hooded jacket warm fleece",
                    ),
                    (
                        "⚡ TOP RATED",
                        "Wireless Collar Mic for Reels & YouTube",
                        "Noise cancellation + plug-and-play Type-C & Lightning support.",
                        "Amazon",
                        "Wireless collar microphone for YouTube and Reels",
                    ),
                    (
                        "✨ BESTSELLER",
                        "Warm White LED Curtain String Lights",
                        "8 flashing modes for bedroom, balcony & festive home decor.",
                        "Flipkart",
                        "Warm white LED curtain string lights home decor",
                    ),
                    (
                        "🎧 HOT DEAL",
                        "ANC True Wireless Earbuds Pro",
                        "Deep bass, low-latency gaming mode & long battery backup.",
                        "Amazon",
                        "ANC true wireless earbuds deep bass",
                    ),
                    (
                        "🚀 CREATOR PICK",
                        "Foldable Tripod Stand with Ring Light",
                        "360° phone holder & 3 color temperature modes for clear videos.",
                        "Flipkart",
                        "Tripod stand with ring light for video recording",
                    ),
                    (
                        "🏠 HOME FAVORITE",
                        "Portable Mini Mixer & Smoothie Blender",
                        "USB rechargeable stainless steel blades for quick shakes.",
                        "Amazon",
                        "Portable USB rechargeable mini blender",
                    ),
                ],
            )


def get_settings() -> dict:
    with duckdb.connect(DB_PATH) as con:
        rows = con.execute("SELECT key, value FROM settings").fetchall()
        return {r[0]: r[1] for r in rows}


def update_setting(key: str, value: str):
    with duckdb.connect(DB_PATH) as con:
        con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", [key, value.strip()])


def get_active_creator_profile(base_settings: dict) -> dict:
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
        return con.execute(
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
    return re.sub(r"(?:₹|Rs\.?|INR)\s?[\d,]+(?:\.\d+)?", "Best Deal Price", str(text), flags=re.IGNORECASE)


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
    5. Provide realistic comparison scores from 75 to 99 for match_score, value_score, and quality_score.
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


# ==========================================
# 5. ROTATING SIDEBAR PRODUCT ADS (EVERY 20s)
# ==========================================
def draw_ads_listing_ui(profile: dict):
    with duckdb.connect(DB_PATH) as con:
        ads_rows = con.execute(
            "SELECT id, badge, title, highlight, store, product_or_url FROM sidebar_ads ORDER BY id ASC"
        ).fetchall()

    st.markdown(
        """
        <div class="ads-panel-header">
            <div style="font-size:13px; font-weight:800; color:#fbbf24;">
                <span class="ads-live-dot"></span>SPONSORED PRODUCT DEALS
            </div>
            <div style="font-size:11px; color:#cbd5e1; margin-top:2px;">
                Auto-rotating live deals every 20 seconds
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not ads_rows:
        st.caption("No active product ads configured.")
        return

    # Rotate window of 3 products automatically every 20 seconds + manual shift
    total = len(ads_rows)
    time_slot = int(time.time() // 20) + st.session_state.get("ad_manual_shift", 0)
    start_idx = time_slot % total
    visible_ads = [ads_rows[(start_idx + i) % total] for i in range(min(3, total))]

    for idx, ad in enumerate(visible_ads):
        ad_id, badge, title, highlight, store, prod_or_url = ad
        aff_url = build_affiliate_link(prod_or_url, store, profile, lead_id=0)

        st.markdown(
            f"""
            <div class="ad-item-card">
                <div class="ad-tag-row">
                    <span class="ad-sponsor-pill">{badge}</span>
                    <span class="ad-store-pill">🏪 {store}</span>
                </div>
                <div class="ad-title">{title}</div>
                <div class="ad-desc">{highlight}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.link_button(
            f"🛒 Check Latest Price ({store})",
            aff_url,
            key=f"side_ad_btn_{ad_id}_{idx}_{time_slot}",
            use_container_width=True,
        )

    if st.button("🔄 Next Deals", key=f"next_ad_btn_{time_slot}", use_container_width=True):
        st.session_state.ad_manual_shift = st.session_state.get("ad_manual_shift", 0) + 1


if hasattr(st, "fragment"):
    @st.fragment(run_every=20)
    def render_rotating_ads_sidebar(profile: dict):
        draw_ads_listing_ui(profile)
else:
    def render_rotating_ads_sidebar(profile: dict):
        draw_ads_listing_ui(profile)


# ==========================================
# 6. INITIALIZE APP & STATE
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
    "ad_manual_shift": 0,
}
for k, v in state_defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ==========================================
# 7. MAIN NAVIGATION TABS
# ==========================================
tab_finder, tab_creator, tab_admin = st.tabs(
    ["⚡ AI Deal Finder", "🚀 Creator SaaS Mode", "🔐 Admin Control Center"]
)

# ------------------------------------------
# TAB 1: PUBLIC SHOPPING ASSISTANT + 20s ROTATING ADS
# ------------------------------------------
with tab_finder:
    col_main, col_ads = st.columns([2.35, 1], gap="large")

    # LEFT MAIN WORKSPACE
    with col_main:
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
                    <span class="feature-chip">🔔 Price-Drop Alerts</span>
                    <span class="feature-chip">🛡️ Policy-Safe Store Links</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        q1, q2, q3 = st.columns(3)
        if q1.button("🧥 Baby jacket under 600", use_container_width=True):
            st.session_state.prefill_q = "Best warm baby winter jacket under 600 in India"
        if q2.button("🎬 AI video editor", use_container_width=True):
            st.session_state.prefill_q = "Best AI video editing software for YouTube and Reels"
        if q3.button("💳 Cashback credit card", use_container_width=True):
            st.session_state.prefill_q = "Best lifetime free cashback credit card for online shopping"

        user_query = st.text_input(
            "Aap kya dhoondh rahe hain? (Product naam, budget, ya direct link paste karein)",
            value=st.session_state.get("prefill_q", ""),
            placeholder="e.g., Wireless mic under 1500 OR https://www.amazon.in/dp/...",
        )

        if st.button("🔍 AI Se Best Options Compare Karein", type="primary", use_container_width=True):
            api_key = get_active_api_key()
            if not api_key:
                st.error("⚠️ GEMINI_API_KEY missing hai! 'Admin Control Center' mein jakar key set karein.")
            elif not user_query.strip():
                st.warning("Kripya apni zaroorat ya product link likhein.")
            elif st.session_state.search_count >= 25:
                st.warning("Session limit poori ho gayi hai. Nayi search ke liye page refresh karein.")
            else:
                with st.spinner("🤖 AI top products aur match scores analyze kar raha hai..."):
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
                    <div style="font-size:14.5px; line-height:1.55;">{res.get('verdict', '')}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            products = res.get("products", [])
            if products:
                cols = st.columns(len(products))
                for idx, prod in enumerate(products):
                    m_score = int(prod.get("match_score", 92))
                    with cols[idx]:
                        st.markdown(
                            f"""
                            <div class="pro-card">
                                <div class="card-header-flex">
                                    <span class="badge-verdict">#{idx + 1} {prod.get('badge_tag', 'TOP PICK')}</span>
                                    <span class="badge-match">⚡ {m_score}% Match</span>
                                </div>
                                <div class="card-prod-name">{prod.get('name', 'Recommended Option')}</div>
                                <div class="card-store-sub">🏪 <b>{prod.get('store', 'Verified')}</b> • 🎯 {prod.get('best_for', 'Best Choice')}</div>
                                <div class="score-bar-wrap">
                                    <div class="score-bar-fill" style="width: {min(100, max(50, m_score))}%;"></div>
                                </div>
                                <div class="box-pro">✅ <b>Pros:</b> {prod.get('pros', '')}</div>
                                <div class="box-con">⚠️ <b>Cons:</b> {prod.get('cons', '')}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

            st.divider()

            # Lead Capture Gate vs. Policy-Safe Bridge Page
            if not st.session_state.unlocked:
                st.markdown(
                    """
                    <div class="gate-box">
                        <h4 style="margin:0 0 6px 0;">🔒 Direct Deal Links & Price-Drop Alert Unlock Karein</h4>
                        <p style="margin:0; font-size:13.5px; color:#cbd5e1;">
                            Verified store buttons kholne aur price girte hi instant alert paane ke liye apna contact darj karein:
                        </p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                with st.form("pro_lead_form"):
                    f1, f2, f3 = st.columns([1, 2, 1])
                    c_type = f1.selectbox("Alert Channel", ["WhatsApp", "Email", "Telegram"])
                    c_val = f2.text_input("Number / Email / Username", placeholder="e.g., +919876543210 ya name@gmail.com")
                    t_budget = f3.text_input("Target Budget (Optional)", placeholder="e.g., Under 500")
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
                            label_name = prod.get("name", "Deal")[:24]
                            st.link_button(
                                f"🛒 Latest Price: {label_name}",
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

    # RIGHT SIDEBAR: AUTO-ROTATING PRODUCT ADS LISTING (EVERY 20 SECONDS)
    with col_ads:
        render_rotating_ads_sidebar(active_profile)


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

        adm_crm, adm_ads, adm_off, adm_cfg, adm_promo = st.tabs(
            ["👥 Leads CRM", "📢 Side Product Ads", "💎 Hybrid Offers", "⚙️ Affiliate & API", "🎬 Reels & Telegram"]
        )

        # Sub-Tab 1: Leads CRM
        with adm_crm:
            if leads_df.empty:
                st.info("Abhi tak koi lead capture nahi hui hai. AI Deal Finder par ek test search karke unlock karein.")
            else:
                st.bar_chart(leads_df["contact_type"].value_counts())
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

        # Sub-Tab 2: Manage 20s Rotating Sidebar Product Ads
        with adm_ads:
            st.write("Yahan add kiye gaye products right-side ad panel mein **har 20 second mein rotate** hote rahenge:")
            with st.form("add_sidebar_ad_form"):
                ad_badge = st.text_input("Ad Badge", value="🔥 HOT DEAL", placeholder="e.g., 🔥 TRENDING / ⚡ BESTSELLER")
                ad_title = st.text_input("Product Title", placeholder="e.g., Winter Fleece Jacket for Kids")
                ad_desc = st.text_input("Short Highlight (1 line)", placeholder="e.g., Soft warm fabric, washable & lightweight.")
                ad_store = st.selectbox("Store / Network", ["Amazon", "Flipkart", "Official Partner"])
                ad_link = st.text_input(
                    "Product Search Keyword OR Direct Product URL",
                    placeholder="e.g., Kids winter jacket OR https://www.amazon.in/dp/...",
                )
                if st.form_submit_button("➕ Add to Rotating Side Ads", type="primary", use_container_width=True):
                    if ad_title.strip() and ad_link.strip():
                        with duckdb.connect(DB_PATH) as con:
                            con.execute(
                                """
                                INSERT INTO sidebar_ads (badge, title, highlight, store, product_or_url)
                                VALUES (?, ?, ?, ?, ?)
                                """,
                                [ad_badge.strip(), ad_title.strip(), ad_desc.strip(), ad_store, ad_link.strip()],
                            )
                        st.success("✅ Product Ad side listing mein add ho gaya!")
                        st.rerun()

            with duckdb.connect(DB_PATH) as con:
                ads_df = con.execute("SELECT * FROM sidebar_ads ORDER BY id DESC").df()
            st.dataframe(ads_df, use_container_width=True)

            if not ads_df.empty:
                del_ad_id = st.number_input("Ad ID Delete Karne Ke Liye Daalein", min_value=1, step=1)
                if st.button("🗑️ Delete Selected Ad"):
                    with duckdb.connect(DB_PATH) as con:
                        con.execute("DELETE FROM sidebar_ads WHERE id = ?", [int(del_ad_id)])
                    st.success(f"Ad #{del_ad_id} delete ho gaya.")
                    st.rerun()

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

        # Sub-Tab 4: Settings & Diagnostics
        with adm_cfg:
            with st.form("pro_settings_form"):
                s_brand = st.text_input("App Brand Name", value=settings.get("brand_name", "DealScout AI"))
                s_amz = st.text_input("Amazon India Associate Tag", value=settings.get("amazon_tag", ""))
                s_cue = st.text_input("Cuelinks / EarnKaro ID", value=settings.get("cuelinks_id", ""))
                s_tg_tok = st.text_input("Telegram Bot Token (Optional)", value=settings.get("telegram_bot_token", ""), type="password")
                s_tg_id = st.text_input("Telegram Channel Chat ID (e.g., @yourchannel)", value=settings.get("telegram_chat_id", ""))
                s_rzp = st.text_input("Razorpay Payment Link (Optional)", value=settings.get("razorpay_link", ""))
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

        # Sub-Tab 5: AI Content & Telegram Broadcast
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
                st.text_area("Copy
