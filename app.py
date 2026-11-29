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

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="DealScout AI - Smart Shopping & Deal Assistant",
    page_icon="🛍️",
    layout="wide",
)

DB_PATH = "hybrid_affiliate.duckdb"


# --- DATABASE INITIALIZATION (DuckDB) ---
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

        # Default Affiliate Tags & Admin Password
        defaults = {
            "amazon_tag": "yourtag-21",
            "cuelinks_id": "123456",
            "admin_password": "admin123",
        }
        for k, v in defaults.items():
            con.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                [k, v],
            )

        # Sample High-Ticket Hybrid Offers (SaaS & Finance)
        offer_count = con.execute("SELECT COUNT(*) FROM hybrid_offers").fetchone()[0]
        if offer_count == 0:
            sample_offers = [
                (
                    "video,edit,reels,youtube,ai",
                    "AI Video & Reels Auto-Editor Pro (Free Trial)",
                    "PartnerStack SaaS",
                    "30% Recurring Commission",
                    "https://example.com/ai-video-tool?ref=yourid",
                ),
                (
                    "hosting,website,blog,wordpress,domain",
                    "High-Speed Cloud Web Hosting + Free Domain",
                    "Impact Partner",
                    "40% Commission per Sale",
                    "https://example.com/cloud-hosting?ref=yourid",
                ),
                (
                    "credit card,cashback,finance,bank,shopping",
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


# --- AUTOMATIC AFFILIATE LINK ENGINE ---
def build_affiliate_link(
    product_or_url: str,
    platform_hint: str,
    settings: dict,
    lead_id: int = 0,
) -> str:
    amazon_tag = settings.get("amazon_tag", "yourtag-21")
    cuelinks_id = settings.get("cuelinks_id", "123456")
    text = product_or_url.strip()

    # Case A: User ne direct URL paste kiya hai
    if text.startswith("http://") or text.startswith("https://"):
        parsed = urlparse(text)
        domain = parsed.netloc.lower()

        if "amazon." in domain:
            asin_match = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", parsed.path)
            if asin_match:
                asin = asin_match.group(1)
                return f"https://www.amazon.in/dp/{asin}?tag={amazon_tag}"
            return f"https://www.amazon.in/s?k={quote(parsed.path)}&tag={amazon_tag}"

        clean_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
        encoded_url = quote(clean_url, safe="")
        return f"https://linksredirect.com/?cid={cuelinks_id}&source=linkkit&sub1=lead_{lead_id}&url={encoded_url}"

    # Case B: AI ne product naam suggest kiya hai -> Auto Search Deep-Link
    encoded_query = quote(text)
    if platform_hint.lower() == "flipkart":
        fk_search = f"https://www.flipkart.com/search?q={encoded_query}"
        return f"https://linksredirect.com/?cid={cuelinks_id}&source=linkkit&sub1=lead_{lead_id}&url={quote(fk_search, safe='')}"

    return f"https://www.amazon.in/s?k={encoded_query}&tag={amazon_tag}"


# --- GEMINI AI ENGINE ---
def get_api_key() -> str:
    if "GEMINI_API_KEY" in st.secrets:
        return st.secrets["GEMINI_API_KEY"]
    return os.environ.get("GEMINI_API_KEY", st.session_state.get("temp_api_key", ""))


def analyze_shopping_query(user_query: str, api_key: str) -> dict:
    client = genai.Client(api_key=api_key)

    prompt = f"""
    You are an expert Indian shopping & digital tools advisor.
    Analyze this user request or pasted product URL: "{user_query}"

    Rules:
    1. Classify intent into one of: ECOMMERCE, SOFTWARE_SAAS, or FINANCE.
    2. Write a short, honest 2-sentence buying verdict in simple Hinglish.
    3. Recommend exactly 3 best options available in India.
    4. NEVER invent or state exact prices (do not write ₹ numbers in product names or descriptions).
    5. For ECOMMERCE, set store to either "Amazon" or "Flipkart". For SOFTWARE_SAAS or FINANCE, set store to "Official Partner".

    Return valid JSON with this exact schema:
    {{
        "category": "ECOMMERCE | SOFTWARE_SAAS | FINANCE",
        "verdict": "Short 2-sentence Hinglish buying advice",
        "products": [
            {{
                "name": "Exact searchable product or tool name",
                "store": "Amazon or Flipkart or Official Partner",
                "best_for": "Who should pick this",
                "pros": "Main strength",
                "cons": "Main limitation"
            }}
        ]
    }}
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.4,
        ),
    )
    return json.loads(response.text)


def generate_social_promo(product_info: str, api_key: str) -> str:
    client = genai.Client(api_key=api_key)
    prompt = f"""
    Create high-converting promotional content in Hinglish for this product/deal: "{product_info}"
    Include:
    1. A 30-second 9:16 Reels/Shorts Hook & Script (directing viewers to the AI Deal Finder link in bio/pinned comment).
    2. A clean Telegram Deal Post (no fake prices, use 'Check Latest Price' call to action).
    """
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    return response.text


# --- INITIALIZE APP ---
init_db()
settings = get_settings()

if "ai_result" not in st.session_state:
    st.session_state.ai_result = None
if "last_query" not in st.session_state:
    st.session_state.last_query = ""
if "unlocked" not in st.session_state:
    st.session_state.unlocked = False
if "current_lead_id" not in st.session_state:
    st.session_state.current_lead_id = 0

# --- NAVIGATION TABS ---
tab_user, tab_admin = st.tabs(["🛍️ AI Shopping & Deal Finder", "🔐 Admin & SaaS Dashboard"])

# ==========================================
# TAB 1: PUBLIC USER SCREEN & BRIDGE PAGE
# ==========================================
with tab_user:
    st.title("🛍️ DealScout AI — Kharidne Se Pehle Sahi Salah Lein")
    st.caption(
        "Apni zaroorat aur budget likhein, ya kisi bhi Amazon/Flipkart product ka link paste karein. "
        "AI 5 second mein best options aur pros/cons nikal kar dega."
    )

    # Quick Example Prompts
    col_ex1, col_ex2, col_ex3 = st.columns(3)
    if col_ex1.button("🎧 Best wireless earbuds under 1500"):
        st.session_state.prefill_query = "Best wireless earbuds under 1500 for calling and bass"
    if col_ex2.button("🎬 Best AI video editing tool"):
        st.session_state.prefill_query = "Best AI video editing tool for YouTube and Reels"
    if col_ex3.button("💳 Best cashback credit card"):
        st.session_state.prefill_query = "Best lifetime free cashback credit card for online shopping"

    default_q = st.session_state.get("prefill_query", "")
    user_query = st.text_input(
        "Aap kya dhoondh rahe hain?",
        value=default_q,
        placeholder="e.g., Best winter jacket under 2000 OR paste https://www.amazon.in/dp/...",
    )

    if st.button("🔍 AI Se Best Options Dhoondhein", type="primary"):
        api_key = get_api_key()
        if not api_key:
            st.error("GEMINI_API_KEY missing hai! Admin Dashboard ya `.streamlit/secrets.toml` mein key set karein.")
        elif not user_query.strip():
            st.warning("Kripya apni zaroorat ya product link likhein.")
        else:
            with st.spinner("AI aapke liye best options compare kar raha hai..."):
                try:
                    result = analyze_shopping_query(user_query, api_key)
                    st.session_state.ai_result = result
                    st.session_state.last_query = user_query
                    st.session_state.unlocked = False
                except Exception as e:
                    st.error(f"AI Error: {e}")

    # Display AI Analysis & Lead Capture Gate
    if st.session_state.ai_result:
        res = st.session_state.ai_result
        st.divider()
        st.subheader("🤖 AI Expert Verdict")
        st.info(res.get("verdict", ""))

        products = res.get("products", [])
        cols = st.columns(len(products) if products else 1)

        for idx, prod in enumerate(products):
            with cols[idx]:
                st.markdown(f"### {idx + 1}. {prod['name']}")
                st.markdown(f"**Best For:** {prod['best_for']}")
                st.success(f"**Pros:** {prod['pros']}")
                st.warning(f"**Cons:** {prod['cons']}")

        st.divider()

        # --- LEAD CAPTURE GATE ---
        if not st.session_state.unlocked:
            st.subheader("🔒 Direct Deal Links & Price-Drop Alert Unlock Karein")
            st.write(
                "In sabhi products ke verified buying links kholne aur price girne par instant alert paane ke liye "
                "apna Email ya WhatsApp/Telegram handle darj karein:"
            )

            with st.form("lead_capture_form"):
                c1, c2 = st.columns([1, 2])
                contact_type = c1.selectbox("Alert Channel", ["Email", "WhatsApp", "Telegram"])
                contact_val = c2.text_input(
                    "Apna Email ya Number/Username likhein",
                    placeholder="e.g., name@gmail.com ya +919876543210",
                )
                consent = st.checkbox(
                    "Main is search ke direct buying links aur future price-drop alerts paane ki anumati deta/deti hoon."
                )
                submitted = st.form_submit_button("🔓 Unlock Deals & Activate Alert", type="primary")

                if submitted:
                    if not contact_val.strip():
                        st.error("Kripya apna Email ya contact number likhein.")
                    elif not consent:
                        st.error("Aage badhne ke liye kripya consent checkbox par tick karein.")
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

        # --- UNLOCKED POLICY-SAFE BRIDGE PAGE ---
        else:
            st.success("✅ Alert Activated! Neeche diye gaye buttons se aap latest price aur offers check kar sakte hain:")

            # 1. If user originally pasted a direct URL, show its auto-converted link first
            if st.session_state.last_query.strip().startswith("http"):
                direct_aff = build_affiliate_link(
                    st.session_state.last_query,
                    "Amazon",
                    settings,
                    st.session_state.current_lead_id,
                )
                st.link_button(
                    "🎯 Open Your Searched Product Deal Page",
                    direct_aff,
                    type="primary",
                )

            # 2. Show AI Recommended Product Buttons
            b_cols = st.columns(len(products) if products else 1)
            for idx, prod in enumerate(products):
                with b_cols[idx]:
                    aff_url = build_affiliate_link(
                        prod["name"],
                        prod.get("store", "Amazon"),
                        settings,
                        st.session_state.current_lead_id,
                    )
                    st.link_button(
                        f"🛒 Check Latest Price: {prod['name'][:28]}...",
                        aff_url,
                        use_container_width=True,
                    )

            # 3. Hybrid High-Ticket Offers (SaaS / Finance Cross-Sell)
            hybrid_matches = get_matching_hybrid_offers(st.session_state.last_query)
            if hybrid_matches:
                st.markdown("#### ⭐ Recommended Partner Offers")
                for offer in hybrid_matches:
                    sep = "&" if "?" in offer[5] else "?"
                    tracked_offer_url = f"{offer[5]}{sep}sub1=lead_{st.session_state.current_lead_id}"
                    st.link_button(
                        f"🚀 {offer[2]} ({offer[3]})",
                        tracked_offer_url,
                    )

    # Mandatory Amazon Associates & ASCI Disclosure
    st.divider()
    st.caption(
        "**Affiliate Disclosure:** As an Amazon Associate, I earn from qualifying purchases. "
        "Is page par maujood kuch links affiliate links hain—inke zariye kharidari karne par aapko koi extra kharch nahi padta, "
        "lekin humein is free AI tool ko chalane mein madad milti hai."
    )


# ==========================================
# TAB 2: ADMIN & SAAS DASHBOARD
# ==========================================
with tab_admin:
    st.header("🔐 Admin & Affiliate Control Panel")

    if "admin_logged_in" not in st.session_state:
        st.session_state.admin_logged_in = False

    if not st.session_state.admin_logged_in:
        pwd = st.text_input("Admin Password Darj Karein (Default: admin123)", type="password")
        if st.button("Login"):
            if pwd == settings.get("admin_password", "admin123"):
                st.session_state.admin_logged_in = True
                st.rerun()
            else:
                st.error("Galat password!")
    else:
        if st.button("Logout"):
            st.session_state.admin_logged_in = False
            st.rerun()

        # Section 1: Affiliate IDs & API Key Configuration
        st.subheader("1️⃣ Affiliate Tags & API Settings")
        with st.form("settings_form"):
            new_amz = st.text_input("Amazon India Associate Tag", value=settings.get("amazon_tag", ""))
            new_cue = st.text_input("Cuelinks / EarnKaro Campaign ID", value=settings.get("cuelinks_id", ""))
            new_pwd = st.text_input("Change Admin Password", value=settings.get("admin_password", ""), type="password")
            temp_key = st.text_input(
                "Gemini API Key (Optional if already in secrets.toml)",
                value=st.session_state.get("temp_api_key", ""),
                type="password",
            )
            if st.form_submit_button("💾 Save Settings"):
                update_setting("amazon_tag", new_amz)
                update_setting("cuelinks_id", new_cue)
                update_setting("admin_password", new_pwd)
                if temp_key.strip():
                    st.session_state.temp_api_key = temp_key.strip()
                st.success("Settings save ho gayi hain!")
                st.rerun()

        st.divider()

        # Section 2: Add High-Ticket Hybrid Offer (SaaS / Finance)
        st.subheader("2️⃣ Add High-Ticket SaaS / Finance Offer")
        with st.form("add_offer_form"):
            o_tags = st.text_input("Trigger Keywords (comma separated)", placeholder="e.g., hosting, website, blog")
            o_title = st.text_input("Offer Title", placeholder="e.g., Hostinger Cloud Plan 40% Off")
            o_plat = st.text_input("Network / Platform", placeholder="e.g., Impact / PartnerStack")
            o_comm = st.text_input("Commission Note (Internal)", placeholder="e.g., 30% Recurring")
            o_url = st.text_input("Your Affiliate Link", placeholder="https://...")
            if st.form_submit_button("➕ Add Hybrid Offer"):
                if o_tags and o_title and o_url:
                    with duckdb.connect(DB_PATH) as con:
                        con.execute(
                            """
                            INSERT INTO hybrid_offers (keyword_tag, title, platform, commission_note, affiliate_url)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            [o_tags, o_title, o_plat, o_comm, o_url],
                        )
                    st.success("Naya hybrid offer add ho gaya!")

        st.divider()

        # Section 3: Captured Leads Database & CSV Export
        st.subheader("3️⃣ Captured Leads Database (DuckDB)")
        with duckdb.connect(DB_PATH) as con:
            leads_df = con.execute("SELECT * FROM leads ORDER BY created_at DESC").df()

        st.dataframe(leads_df, use_container_width=True)
        if not leads_df.empty:
            csv_data = leads_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "📥 Download Leads as CSV",
                data=csv_data,
                file_name="dealscout_leads.csv",
                mime="text/csv",
            )

        st.divider()

        # Section 4: 1-Click Reels & Telegram Content Generator
        st.subheader("4️⃣ 1-Click Reels & Telegram Traffic Post Generator")
        promo_input = st.text_input(
            "Product ya Category likhein jiske liye video script chahiye:",
            placeholder="e.g., Best winter jackets under 1500",
        )
        if st.button("✨ Generate Reels Script & Telegram Post"):
            api_key = get_api_key()
            if not api_key:
                st.error("Pehle Gemini API Key set karein.")
            elif promo_input.strip():
                with st.spinner("Script likhi ja rahi hai..."):
                    script_out = generate_social_promo(promo_input, api_key)
                    st.markdown(script_out)
