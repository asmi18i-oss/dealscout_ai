import json
import os
import re
from datetime import datetime
from urllib.parse import quote, urlparse, urlunparse

import duckdb
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

# ==========================================
# 1. PAGE CONFIG & PROFESSIONAL SAAS STYLING
# ==========================================
st.set_page_config(
    page_title="DealScout AI | Smart Shopping & Deal Intelligence",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DB_PATH = "hybrid_affiliate_v2.duckdb"
MODEL_CANDIDATES = [
    "gemini-3.8-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]


def inject_professional_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', sans-serif;
        }

        /* Clean up default Streamlit top bar clutter while keeping controls usable */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}

        /* Hero Section */
        .hero-container {
            background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 55%, #064e3b 100%);
            border: 1px solid rgba(99, 102, 241, 0.35);
            border-radius: 18px;
            padding: 28px 24px;
            margin-bottom: 20px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.25);
        }
        .hero-badge {
            display: inline-block;
            background: rgba(16, 185, 129, 0.18);
            color: #34d399;
            border: 1px solid rgba(52, 211, 153, 0.4);
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 0.6px;
            text-transform: uppercase;
            margin-bottom: 10px;
        }
        .hero-title {
            color: #ffffff;
            font-size: 30px;
            font-weight: 800;
            line-height: 1.2;
            margin: 0 0 10px 0;
        }
        .hero-subtitle {
            color: #cbd5e1;
            font-size: 15px;
            line-height: 1.5;
            margin: 0 0 14px 0;
        }
        .trust-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }
        .trust-pill {
            background: rgba(255, 255, 255, 0.08);
            color: #e2e8f0;
            padding: 5px 11px;
            border-radius: 8px;
            font-size: 12px;
            font-weight: 500;
        }

        /* AI Verdict Card */
        .verdict-box {
            background: linear-gradient(90deg, rgba(79, 70, 229, 0.14) 0%, rgba(16, 185, 129, 0.10) 100%);
            border-left: 4px solid #6366f1;
            border-radius: 12px;
            padding: 16px 18px;
            margin: 14px 0 20px 0;
        }
        .verdict-label {
            color: #818cf8;
            font-size: 12px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }
        .verdict-text {
            font-size: 15px;
            line-height: 1.55;
            margin: 0;
        }

        /* Product Comparison Cards */
        .product-card {
            background: rgba(30, 41, 59, 0.55);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 16px;
            padding: 18px;
            margin-bottom: 14px;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
        }
        .card-top-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }
        .rank-badge {
            background: #4f46e5;
            color: #ffffff;
            font-size: 11px;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 6px;
        }
        .store-badge {
            background: rgba(16, 185, 129, 0.16);
            color: #34d399;
            border: 1px solid rgba(52, 211, 153, 0.35);
            font-size: 11px;
            font-weight: 600;
            padding: 3px 9px;
            border-radius: 6px;
        }
        .product-title {
            font-size: 17px;
            font-weight: 700;
            margin: 6px 0 8px 0;
            line-height: 1.35;
        }
        .best-for-tag {
            font-size: 13px;
            color: #94a3b8;
            margin-bottom: 10px;
        }
        .pro-line {
            background: rgba(16, 185, 129, 0.12);
            border-left: 3px solid #10b981;
            padding: 8px 10px;
            border-radius: 6px;
            font-size: 13px;
            margin-bottom: 8px;
        }
        .con-line {
            background: rgba(245, 158, 11, 0.12);
            border-left: 3px solid #f59e0b;
            padding: 8px 10px;
            border-radius: 6px;
            font-size: 13px;
        }

        /* Lead Unlock Gate Card */
        .unlock-banner {
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.14), rgba(59, 130, 246, 0.14));
            border: 1px solid rgba(52, 211, 153, 0.4);
            border-radius: 14px;
            padding: 18px;
            margin-bottom: 14px;
        }

        /* KPI Cards in Admin */
        .kpi-card {
            background: rgba(30, 41, 59, 0.6);
            border: 1px solid rgba(148, 163, 184, 0.2);
            border-radius: 12px;
            padding: 14px 16px;
            text-align: center;
            margin-bottom: 10px;
        }
        .kpi-num {
            font-size: 24px;
            font-weight: 800;
            color: #34d399;
        }
        .kpi-label {
            font-size: 12px;
            color: #94a3b8;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==========================================
# 2. AUTO-HEALING SECRETS & DATABASE LAYER
# ==========================================
def get_secret(key: str, default: str = "") -> str:
    try:
        if key in st.secrets and str(st.secrets[key]).strip():
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    env_val = os.environ.get(key, "").strip()
    if env_val:
        return env_val
    return default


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
                contact VARCHAR,
                contact_type VARCHAR,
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

        defaults = {
            "amazon_tag": get_secret("AMAZON_TAG", "yourtag-21"),
            "cuelinks_id": get_secret("CUELINKS_ID", "123456"),
            "admin_password": get_secret("ADMIN_PASSWORD", "admin123"),
        }
        for k, v in defaults.items():
            con.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                [k, v],
            )

        # Sync secrets if user configured them in Streamlit Cloud Secrets
        for secret_key, db_key in [
            ("AMAZON_TAG", "amazon_tag"),
            ("CUELINKS_ID", "cuelinks_id"),
            ("ADMIN_PASSWORD", "admin_password"),
        ]:
            sec_val = get_secret(secret_key, "")
            if sec_val:
                con.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    [db_key, sec_val],
                )

        offer_count = con.execute("SELECT COUNT(*) FROM hybrid_offers").fetchone()[0]
        if offer_count == 0:
            sample_offers = [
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
                sample_offers,
            )


def get_settings() -> dict:
    with duckdb.connect(DB_PATH) as con:
        rows = con.execute("SELECT key, value FROM settings").fetchall()
        return {r[0]: r[1] for r in rows}


def update_setting(key: str, value: str):
    with duckdb.connect(DB_PATH) as con:
        con.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            [key, value.strip()],
        )


def save_lead(contact: str, contact_type: str, query: str, category: str, consent: bool) -> int:
    with duckdb.connect(DB_PATH) as con:
        lead_id = con.execute(
            """
            INSERT INTO leads (contact, contact_type, query, category, consent, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            [contact.strip(), contact_type, query.strip(), category, consent, datetime.now()],
        ).fetchone()[0]
        return lead_id


def get_matching_hybrid_offers(query: str) -> list:
    query_lower = query.lower()
    with duckdb.connect(DB_PATH) as con:
        offers = con.execute(
            "SELECT id, keyword_tag, title, platform, commission_note, affiliate_url FROM hybrid_offers"
        ).fetchall()

    matched = []
    for offer in offers:
        tags = [t.strip().lower() for t in offer[1].split(",")]
        if any(tag and tag in query_lower for tag in tags):
            matched.append(offer)
    return matched


# ==========================================
# 3. UNIVERSAL AUTO-AFFILIATE LINK ENGINE
# ==========================================
def build_affiliate_link(
    product_or_url: str,
    platform_hint: str,
    settings: dict,
    lead_id: int = 0,
) -> str:
    amazon_tag = settings.get("amazon_tag", "yourtag-21")
    cuelinks_id = settings.get("cuelinks_id", "123456")
    text = product_or_url.strip()

    # Case A: Direct URL pasted by user
    if text.startswith("http://") or text.startswith("https://"):
        parsed = urlparse(text)
        domain = parsed.netloc.lower()

        if "amazon." in domain or "amzn." in domain:
            asin_match = re.search(r"/(?:dp|gp/product|aw/d)/([A-Z0-9]{10})", parsed.path)
            if asin_match:
                asin = asin_match.group(1)
                return f"https://www.amazon.in/dp/{asin}?tag={amazon_tag}"
            # Fallback if short link without ASIN in path
            slug = re.sub(r"[^a-zA-Z0-9]+", " ", parsed.path).strip() or "trending deals"
            return f"https://www.amazon.in/s?k={quote(slug)}&tag={amazon_tag}"

        clean_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
        encoded_url = quote(clean_url, safe="")
        return (
            f"https://linksredirect.com/?cid={cuelinks_id}&source=linkkit"
            f"&sub1=lead_{lead_id}&url={encoded_url}"
        )

    # Case B: AI-recommended product name -> Auto Deep-Link
    encoded_query = quote(text)
    if platform_hint.lower() == "flipkart":
        fk_search = f"https://www.flipkart.com/search?q={encoded_query}"
        return (
            f"https://linksredirect.com/?cid={cuelinks_id}&source=linkkit"
            f"&sub1=lead_{lead_id}&url={quote(fk_search, safe='')}"
        )

    return f"https://www.amazon.in/s?k={encoded_query}&tag={amazon_tag}"


# ==========================================
# 4. AUTO-FALLBACK GEMINI AI ENGINE
# ==========================================
def get_active_api_key() -> str:
    sec = get_secret("GEMINI_API_KEY", "")
    if sec:
        return sec
    return st.session_state.get("temp_api_key", "").strip()


def clean_json_response(raw_text: str) -> str:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def generate_with_auto_fallback(client: genai.Client, prompt: str, json_mode: bool = False) -> str:
    # Prioritize last known working model in this session
    ordered_models = list(MODEL_CANDIDATES)
    cached_model = st.session_state.get("working_gemini_model")
    if cached_model and cached_model in ordered_models:
        ordered_models.remove(cached_model)
        ordered_models.insert(0, cached_model)

    last_error = None
    for model_name in ordered_models:
        try:
            config = (
                types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.35,
                )
                if json_mode
                else types.GenerateContentConfig(temperature=0.6)
            )
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )
            if response and response.text:
                st.session_state.working_gemini_model = model_name
                return response.text
        except Exception as err:
            last_error = err
            continue

    raise RuntimeError(f"All Gemini models failed. Last error: {last_error}")


def analyze_shopping_query(user_query: str, api_key: str) -> dict:
    client = genai.Client(api_key=api_key)
    prompt = f"""
    You are an expert Indian shopping, SaaS software, and personal finance advisor.
    Analyze this user request or pasted product URL: "{user_query}"

    Strict Rules:
    1. Classify intent into one of: ECOMMERCE, SOFTWARE_SAAS, or FINANCE.
    2. Write a crisp, helpful 2-sentence buying verdict in natural Hinglish.
    3. Recommend exactly 3 best options available in India.
    4. NEVER write exact prices or ₹ numbers in product names, pros, or cons (compliance rule).
    5. For ECOMMERCE, set store to either "Amazon" or "Flipkart". For SOFTWARE_SAAS or FINANCE, set store to "Official Partner".

    Return ONLY valid JSON matching this schema:
    {{
        "category": "ECOMMERCE | SOFTWARE_SAAS | FINANCE",
        "verdict": "Short 2-sentence Hinglish buying advice",
        "products": [
            {{
                "name": "Exact searchable product or tool name",
                "store": "Amazon or Flipkart or Official Partner",
                "best_for": "Ideal user profile",
                "pros": "Key advantage",
                "cons": "Key limitation"
            }}
        ]
    }}
    """
    raw_output = generate_with_auto_fallback(client, prompt, json_mode=True)
    return json.loads(clean_json_response(raw_output))


def generate_social_promo(product_info: str, api_key: str) -> str:
    client = genai.Client(api_key=api_key)
    prompt = f"""
    Create high-converting promotional content in Hinglish for: "{product_info}"
    Include:
    1. A 30-second 9:16 Reels/Shorts Hook & Script (telling viewers to check the AI Deal Finder link in bio/pinned comment).
    2. A clean Telegram Deal Post (no fake static prices; use 'Check Latest Price' call-to-action).
    """
    return generate_with_auto_fallback(client, prompt, json_mode=False)


# ==========================================
# 5. APP INITIALIZATION & STATE
# ==========================================
inject_professional_css()
init_db()
settings = get_settings()

defaults_state = {
    "ai_result": None,
    "last_query": "",
    "unlocked": False,
    "current_lead_id": 0,
    "search_count": 0,
    "admin_logged_in": False,
    "working_gemini_model": MODEL_CANDIDATES[0],
}
for k, v in defaults_state.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ==========================================
# 6. MAIN NAVIGATION TABS
# ==========================================
tab_user, tab_admin = st.tabs(["⚡ AI Deal Finder", "🔐 Admin & SaaS Panel"])

# ------------------------------------------
# TAB 1: PUBLIC SHOPPING ASSISTANT & BRIDGE
# ------------------------------------------
with tab_user:
    st.markdown(
        """
        <div class="hero-container">
            <div class="hero-badge">⚡ AI-Powered Deal Intelligence</div>
            <h1 class="hero-title">DealScout AI — Kharidne Se Pehle Sahi Salah Lein</h1>
            <p class="hero-subtitle">
                Apni zaroorat aur budget likhein, ya kisi bhi Amazon/Flipkart product ka link paste karein.
                AI 5 second mein unbiased comparison, pros/cons aur best deal links nikal kar dega.
            </p>
            <div class="trust-pills">
                <span class="trust-pill">✅ Unbiased AI Comparison</span>
                <span class="trust-pill">🔔 Price-Drop Alerts</span>
                <span class="trust-pill">🛡️ Verified Store Links</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Quick-Start Suggestion Chips
    c_chip1, c_chip2, c_chip3 = st.columns(3)
    if c_chip1.button("🧥 Winter jacket under 1500", use_container_width=True):
        st.session_state.prefill_query = "Best stylish winter jacket under 1500 in India"
    if c_chip2.button("🎬 AI video editor for Reels", use_container_width=True):
        st.session_state.prefill_query = "Best AI video editing tool for YouTube and Instagram Reels"
    if c_chip3.button("💳 Best cashback credit card", use_container_width=True):
        st.session_state.prefill_query = "Best lifetime free cashback credit card for online shopping"

    user_query = st.text_input(
        "Aap kya dhoondh rahe hain?",
        value=st.session_state.get("prefill_query", ""),
        placeholder="e.g., Baby jacket under 600 OR paste https://www.amazon.in/dp/...",
    )

    if st.button("🔍 AI Se Best Options Dhoondhein", type="primary", use_container_width=True):
        api_key = get_active_api_key()
        if not api_key:
            st.error("⚠️ GEMINI_API_KEY missing hai! 'Admin & SaaS Panel' tab mein jakar apni key set karein.")
        elif not user_query.strip():
            st.warning("Kripya apni zaroorat ya kisi product ka link likhein.")
        elif st.session_state.search_count >= 15:
            st.warning("Session search limit (15) poori ho gayi hai. Nayi search ke liye page refresh karein.")
        else:
            with st.spinner("🤖 AI best options compare kar raha hai..."):
                try:
                    result = analyze_shopping_query(user_query, api_key)
                    st.session_state.ai_result = result
                    st.session_state.last_query = user_query
                    st.session_state.unlocked = False
                    st.session_state.search_count += 1
                except Exception as exc:
                    st.error(f"AI Service Temporarily Busy: {exc}")

    # Display AI Results
    if st.session_state.ai_result:
        res = st.session_state.ai_result
        verdict_text = res.get("verdict", "")

        st.markdown(
            f"""
            <div class="verdict-box">
                <div class="verdict-label">🤖 AI Expert Buying Verdict</div>
                <p class="verdict-text">{verdict_text}</p>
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
                        <div class="product-card">
                            <div class="card-top-row">
                                <span class="rank-badge">TOP PICK #{idx + 1}</span>
                                <span class="store-badge">{prod.get('store', 'Verified Store')}</span>
                            </div>
                            <div class="product-title">{prod.get('name', 'Recommended Option')}</div>
                            <div class="best-for-tag">🎯 <b>Best For:</b> {prod.get('best_for', 'Everyday Use')}</div>
                            <div class="pro-line">✅ <b>Pros:</b> {prod.get('pros', '')}</div>
                            <div class="con-line">⚠️ <b>Cons:</b> {prod.get('cons', '')}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        st.divider()

        # Lead Capture Gate vs. Policy-Safe Bridge Page
        if not st.session_state.unlocked:
            st.markdown(
                """
                <div class="unlock-banner">
                    <h3 style="margin:0 0 6px 0;">🔒 Direct Deal Links & Price-Drop Alert Unlock Karein</h3>
                    <p style="margin:0; font-size:14px; color:#cbd5e1;">
                        In sabhi products ke verified store links kholne aur price girne par instant alert paane ke liye
                        apna Email ya WhatsApp/Telegram darj karein:
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.form("lead_capture_form"):
                c1, c2 = st.columns([1, 2])
                contact_type = c1.selectbox("Alert Channel", ["WhatsApp", "Email", "Telegram"])
                contact_val = c2.text_input(
                    "Apna Number / Email / Username likhein",
                    placeholder="e.g., +919876543210 ya name@gmail.com",
                )
                consent = st.checkbox(
                    "Main is search ke direct buying links aur future price-drop alerts paane ki anumati deta/deti hoon."
                )
                submitted = st.form_submit_button(
                    "🔓 Unlock Deals & Activate Alert",
                    type="primary",
                    use_container_width=True,
                )

                if submitted:
                    if not contact_val.strip():
                        st.error("Kripya apna Email ya contact number darj karein.")
                    elif not consent:
                        st.error("Aage badhne ke liye consent checkbox par tick zaroor karein.")
                    else:
                        lead_id = save_lead(
                            contact=contact_val,
                            contact_type=contact_type,
                            query=st.session_state.last_query,
                            category=res.get("category", "ECOMMERCE"),
                            consent=consent,
                        )
                        st.session_state.current_lead_id = lead_id
                        st.session_state.unlocked = True
                        st.rerun()
        else:
            st.success("✅ Alert Activated! Neeche diye gaye buttons se latest price aur offers check karein:")

            # If user pasted a direct link originally, show its auto-tagged deal button first
            if st.session_state.last_query.strip().startswith("http"):
                direct_aff = build_affiliate_link(
                    st.session_state.last_query,
                    "Amazon",
                    settings,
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
                        aff_url = build_affiliate_link(
                            prod.get("name", ""),
                            prod.get("store", "Amazon"),
                            settings,
                            st.session_state.current_lead_id,
                        )
                        short_name = prod.get("name", "Deal")[:28]
                        st.link_button(
                            f"🛒 Check Latest Price: {short_name}",
                            aff_url,
                            use_container_width=True,
                        )

            # High-Ticket Hybrid Partner Offers
            hybrid_matches = get_matching_hybrid_offers(st.session_state.last_query)
            if hybrid_matches:
                st.markdown("#### ⭐ Recommended Partner Offers")
                for offer in hybrid_matches:
                    sep = "&" if "?" in offer[5] else "?"
                    tracked_offer_url = f"{offer[5]}{sep}sub1=lead_{st.session_state.current_lead_id}"
                    st.link_button(
                        f"🚀 {offer[2]} ({offer[3]})",
                        tracked_offer_url,
                        use_container_width=True,
                    )

    # Mandatory Affiliate & ASCI Disclosure Footer
    st.divider()
    st.caption(
        "**Affiliate Disclosure:** As an Amazon Associate, I earn from qualifying purchases. "
        "Is page par maujood kuch links affiliate links hain—inke zariye kharidari karne par aapko koi extra charge nahi lagta, "
        "lekin humein is free AI tool ko chalane mein madad milti hai."
    )


# ------------------------------------------
# TAB 2: ADMIN & SAAS CONTROL PANEL
# ------------------------------------------
with tab_admin:
    st.subheader("🔐 Admin & SaaS Control Panel")

    if not st.session_state.admin_logged_in:
        st.info("💡 **Login Guide:** Default password **`admin123`** hai (ya agar aapne Streamlit Secrets mein `ADMIN_PASSWORD` set kiya hai toh woh daalein).")
        with st.form("admin_login_form"):
            pwd_input = st.text_input("Admin Password", type="password", placeholder="Enter password...")
            login_btn = st.form_submit_button("🔓 Login to Dashboard", type="primary", use_container_width=True)
            if login_btn:
                valid_passwords = {
                    settings.get("admin_password", "admin123"),
                    get_secret("ADMIN_PASSWORD", "admin123"),
                }
                if pwd_input in valid_passwords:
                    st.session_state.admin_logged_in = True
                    st.rerun()
                else:
                    st.error("❌ Galat password! Default password 'admin123' try karein.")
    else:
        top_bar1, top_bar2 = st.columns([3, 1])
        top_bar1.caption(f"Active AI Engine: **`{st.session_state.working_gemini_model}`**")
        if top_bar2.button("🚪 Logout", use_container_width=True):
            st.session_state.admin_logged_in = False
            st.rerun()

        # Load Leads Data for KPIs
        with duckdb.connect(DB_PATH) as con:
            leads_df = con.execute("SELECT * FROM leads ORDER BY created_at DESC").df()

        total_leads = len(leads_df)
        ecom_leads = int((leads_df["category"] == "ECOMMERCE").sum()) if total_leads > 0 else 0
        hybrid_leads = total_leads - ecom_leads

        k1, k2, k3 = st.columns(3)
        k1.markdown(
            f'<div class="kpi-card"><div class="kpi-num">{total_leads}</div><div class="kpi-label">Total Leads</div></div>',
            unsafe_allow_html=True,
        )
        k2.markdown(
            f'<div class="kpi-card"><div class="kpi-num">{ecom_leads}</div><div class="kpi-label">E-Commerce Leads</div></div>',
            unsafe_allow_html=True,
        )
        k3.markdown(
            f'<div class="kpi-card"><div class="kpi-num">{hybrid_leads}</div><div class="kpi-label">SaaS / Finance Leads</div></div>',
            unsafe_allow_html=True,
        )

        sub_leads, sub_settings, sub_offers, sub_promo = st.tabs(
            ["👥 Leads CRM", "⚙️ Affiliate & API", "💎 Hybrid Offers", "🎬 Reels & Telegram"]
        )

        # Sub-Tab 1: Leads Database
        with sub_leads:
            if leads_df.empty:
                st.info("Abhi tak koi lead capture nahi hui hai. Pehle AI Deal Finder par ek test search karke unlock karein.")
            else:
                st.dataframe(leads_df, use_container_width=True)
                csv_bytes = leads_df.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "📥 Download All Leads (CSV)",
                    data=csv_bytes,
                    file_name=f"dealscout_leads_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    type="primary",
                    use_container_width=True,
                )

        # Sub-Tab 2: Affiliate Tags & Diagnostics
        with sub_settings:
            with st.form("settings_form"):
                new_amz = st.text_input("Amazon India Associate Tag", value=settings.get("amazon_tag", ""))
                new_cue = st.text_input("Cuelinks / EarnKaro Campaign ID", value=settings.get("cuelinks_id", ""))
                new_pwd = st.text_input("Admin Password", value=settings.get("admin_password", ""), type="password")
                temp_key = st.text_input(
                    "Gemini API Key (Optional if set in Streamlit Secrets)",
                    value=st.session_state.get("temp_api_key", ""),
                    type="password",
                )
                if st.form_submit_button("💾 Save Configuration", type="primary", use_container_width=True):
                    update_setting("amazon_tag", new_amz)
                    update_setting("cuelinks_id", new_cue)
                    update_setting("admin_password", new_pwd)
                    if temp_key.strip():
                        st.session_state.temp_api_key = temp_key.strip()
                    st.success("✅ Settings save ho gayi hain!")
                    st.rerun()

            if st.button("🩺 Run Auto-Diagnostic Check", use_container_width=True):
                key = get_active_api_key()
                if not key:
                    st.error("❌ GEMINI_API_KEY nahi mili. Upar box mein ya Streamlit Secrets mein daalein.")
                else:
                    try:
                        client = genai.Client(api_key=key)
                        reply = generate_with_auto_fallback(client, "Reply with OK in one word.", json_mode=False)
                        st.success(f"✅ AI Connection Healthy! Working Model: `{st.session_state.working_gemini_model}` ({reply.strip()})")
                    except Exception as e:
                        st.error(f"❌ Diagnostic Failed: {e}")

        # Sub-Tab 3: Manage High-Ticket Hybrid Offers
        with sub_offers:
            with st.form("add_offer_form"):
                o_tags = st.text_input("Trigger Keywords (comma separated)", placeholder="e.g., hosting, website, blog")
                o_title = st.text_input("Offer Title", placeholder="e.g., Hostinger Cloud Plan 40% Off")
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
                        st.success("✅ Naya partner offer add ho gaya!")
                        st.rerun()

            with duckdb.connect(DB_PATH) as con:
                offers_df = con.execute("SELECT * FROM hybrid_offers").df()
            st.dataframe(offers_df, use_container_width=True)

        # Sub-Tab 4: Traffic Content Generator
        with sub_promo:
            promo_topic = st.text_input(
                "Product ya Category likhein:",
                placeholder="e.g., Best baby winter jackets under 600",
            )
            if st.button("✨ Generate Reels Script & Telegram Post", type="primary", use_container_width=True):
                api_key = get_active_api_key()
                if not api_key:
                    st.error("Pehle Gemini API Key set karein.")
                elif promo_topic.strip():
                    with st.spinner("Script taiyar ho rahi hai..."):
                        try:
                            output = generate_social_promo(promo_topic, api_key)
                            st.markdown(output)
                        except Exception as e:
                            st.error(f"Error: {e}")
