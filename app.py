import base64
import hashlib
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

st.set_page_config(page_title="DealScout AI | Smart Shopping & 3D Deals", page_icon="🛍️", layout="wide", initial_sidebar_state="collapsed")

DB_PATH = "dealscout_v9.duckdb"
MODELS = ["gemini-3.8-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
FALLBACK_IMG = (
    "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='600' height='340'%3E"
    "%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0%25' stop-color='%231e1b4b'/%3E"
    "%3Cstop offset='100%25' stop-color='%23065f46'/%3E%3C/linearGradient%3E%3C/defs%3E"
    "%3Crect width='100%25' height='100%25' fill='url(%23g)'/%3E"
    "%3Ctext x='50%25' y='46%25' dominant-baseline='middle' text-anchor='middle' fill='%2334d399' "
    "font-family='sans-serif' font-size='22' font-weight='bold'%3EVERIFIED STORE DEAL%3C/text%3E"
    "%3Ctext x='50%25' y='60%25' dominant-baseline='middle' text-anchor='middle' fill='%23f8fafc' "
    "font-family='sans-serif' font-size='15'%3EClick Below to Check Latest Price%3C/text%3E%3C/svg%3E"
)


def get_shopping_brand_logo(brand_name: str) -> str:
    clean_title = brand_name.replace("AI", "").strip() or "DealScout"
    return (
        '<div style="display:inline-flex;align-items:center;gap:12px;">'
        '<svg width="48" height="48" viewBox="0 0 52 52" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<defs>'
        '<linearGradient id="bagGrad" x1="4" y1="4" x2="48" y2="48" gradientUnits="userSpaceOnUse">'
        '<stop offset="0%" stop-color="#4F46E5"/><stop offset="55%" stop-color="#0EA5E9"/><stop offset="100%" stop-color="#10B981"/>'
        '</linearGradient>'
        '<linearGradient id="shineGrad" x1="12" y1="10" x2="38" y2="42" gradientUnits="userSpaceOnUse">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.35"/><stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '</linearGradient>'
        '</defs>'
        '<rect x="2" y="2" width="48" height="48" rx="14" fill="url(#bagGrad)"/>'
        '<rect x="2" y="2" width="48" height="48" rx="14" fill="url(#shineGrad)"/>'
        '<path d="M19 19V16C19 12.134 22.134 9 26 9C29.866 9 33 12.134 33 16V19" stroke="#FFFFFF" stroke-width="2.6" stroke-linecap="round"/>'
        '<path d="M13 19H39L37.2 39.5C37.05 41.2 35.6 42.5 33.9 42.5H18.1C16.4 42.5 14.95 41.2 14.8 39.5L13 19Z" fill="#0F172A" fill-opacity="0.28" stroke="#FFFFFF" stroke-width="2.4" stroke-linejoin="round"/>'
        '<path d="M26 24.5L27.4 28.1L31 29.5L27.4 30.9L26 34.5L24.6 30.9L21 29.5L24.6 28.1L26 24.5Z" fill="#FDE047"/>'
        '</svg>'
        '<div>'
        f'<div style="font-family:\'Outfit\',sans-serif;font-size:23px;font-weight:800;letter-spacing:-0.4px;color:#ffffff;line-height:1.1;">'
        f'{clean_title} <span style="background:linear-gradient(90deg,#38bdf8,#34d399);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">AI</span>'
        '</div>'
        '<div style="font-size:12px;font-weight:600;color:#93c5fd;letter-spacing:0.3px;">Smart Shopping & Deal Finder</div>'
        '</div></div>'
    )


def inject_css():
    st.markdown(
        """<style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Outfit:wght@600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'DM Sans', sans-serif;
            font-size: 16px;
            color: #f8fafc;
        }
        h1, h2, h3, h4, .hero-title, .pic-title {
            font-family: 'Outfit', sans-serif !important;
        }
        #MainMenu, footer { visibility: hidden; }

        /* Rich Aurora Mesh + Cyber Grid App Background */
        [data-testid="stAppViewContainer"] {
            background-color: #060913;
            background-image:
                radial-gradient(at 12% 8%, rgba(79, 70, 229, 0.28) 0px, transparent 48%),
                radial-gradient(at 88% 14%, rgba(14, 165, 233, 0.22) 0px, transparent 45%),
                radial-gradient(at 50% 92%, rgba(16, 185, 129, 0.20) 0px, transparent 52%),
                linear-gradient(rgba(255, 255, 255, 0.025) 1px, transparent 1px),
                linear-gradient(90deg, rgba(255, 255, 255, 0.025) 1px, transparent 1px);
            background-size: 100% 100%, 100% 100%, 100% 100%, 36px 36px, 36px 36px;
        }
        [data-testid="stHeader"] {
            background: transparent !important;
        }

        /* Crisp Inputs & Buttons */
        .stTextInput input, .stSelectbox div[data-baseweb="select"] {
            font-size: 16px !important;
            color: #f8fafc !important;
            background-color: rgba(15, 23, 42, 0.85) !important;
            border-radius: 12px !important;
        }
        .stButton button, .stLinkButton a {
            font-family: 'Outfit', sans-serif !important;
            font-size: 14.5px !important;
            font-weight: 700 !important;
            border-radius: 11px !important;
            padding: 9px 14px !important;
            transition: transform 0.2s ease, box-shadow 0.2s ease !important;
        }
        .stButton button:hover, .stLinkButton a:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 18px rgba(14, 165, 233, 0.28);
        }

        /* Professional Segmented Pill Tabs (Center Navigation) */
        [data-testid="stTabs"] [role="tablist"], .stTabs [data-baseweb="tab-list"] {
            background: rgba(15, 23, 42, 0.88);
            border: 1px solid rgba(99, 102, 241, 0.38);
            border-radius: 16px;
            padding: 6px;
            gap: 8px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
            margin-bottom: 14px;
        }
        [data-testid="stTabs"] [role="tab"], .stTabs [data-baseweb="tab"] {
            font-family: 'Outfit', sans-serif !important;
            font-size: 15px !important;
            font-weight: 700 !important;
            color: #cbd5e1 !important;
            border-radius: 11px !important;
            padding: 10px 18px !important;
            border: none !important;
            background: transparent !important;
            transition: all 0.25s ease !important;
        }
        [data-testid="stTabs"] [role="tab"]:hover, .stTabs [data-baseweb="tab"]:hover {
            color: #ffffff !important;
            background: rgba(255, 255, 255, 0.08) !important;
        }
        [data-testid="stTabs"] [role="tab"][aria-selected="true"], .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, #4f46e5 0%, #0ea5e9 55%, #10b981 100%) !important;
            color: #ffffff !important;
            box-shadow: 0 4px 16px rgba(14, 165, 233, 0.42) !important;
        }
        [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
            display: none !important;
        }

        /* Top Navbar */
        .pro-header {
            background: linear-gradient(90deg, rgba(15,23,42,0.92) 0%, rgba(30,27,75,0.90) 55%, rgba(6,78,59,0.88) 100%);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(129,140,248,0.42);
            border-radius: 18px;
            padding: 14px 20px;
            margin-bottom: 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            box-shadow: 0 12px 32px rgba(0,0,0,0.35);
        }
        .header-badges { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .h-pill {
            background: rgba(16,185,129,0.18); color: #6ee7b7; border: 1px solid rgba(52,211,153,0.45);
            padding: 5px 12px; border-radius: 999px; font-size: 12px; font-weight: 700;
        }
        .h-user {
            background: rgba(255,255,255,0.09); color: #f8fafc; border: 1px solid rgba(255,255,255,0.18);
            padding: 5px 12px; border-radius: 999px; font-size: 13px; font-weight: 600;
        }

        /* Hero Card */
        .hero-card {
            background: linear-gradient(135deg, rgba(30,27,75,0.88) 0%, rgba(15,23,42,0.94) 55%, rgba(6,78,59,0.85) 100%);
            border: 1px solid rgba(56,189,248,0.4); border-radius: 20px;
            padding: 24px; margin-bottom: 16px; box-shadow: 0 14px 36px rgba(0,0,0,0.35);
        }
        .pill-green {
            display: inline-block; background: rgba(56,189,248,0.18); color: #7dd3fc;
            border: 1px solid rgba(56,189,248,0.45); padding: 4px 12px; border-radius: 999px;
            font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; margin-bottom: 10px;
        }
        .hero-title { color: #ffffff; font-size: 28px; font-weight: 800; line-height: 1.24; margin: 0 0 8px 0; }
        .hero-sub { color: #e2e8f0; font-size: 15.5px; line-height: 1.55; margin: 0; }

        /* 3D Rotating Spotlight Ads & Showroom Cards */
        @keyframes flip3DIn {
            0% {
                opacity: 0;
                transform: perspective(950px) rotateY(26deg) translateY(18px) scale(0.95);
            }
            100% {
                opacity: 1;
                transform: perspective(950px) rotateY(-2deg) translateY(0px) scale(1);
            }
        }
        @keyframes shimmerBar {
            0% { background-position: 0% 50%; }
            100% { background-position: 200% 50%; }
        }

        .ads-3d-header {
            background: linear-gradient(135deg, rgba(30,27,75,0.92), rgba(15,23,42,0.95));
            border: 1px solid rgba(56,189,248,0.45);
            border-radius: 16px;
            padding: 13px 15px;
            margin-bottom: 14px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.3);
        }
        .pulse-line {
            height: 3px;
            width: 100%;
            margin-top: 8px;
            border-radius: 999px;
            background: linear-gradient(90deg, #4f46e5, #38bdf8, #10b981, #4f46e5);
            background-size: 200% 100%;
            animation: shimmerBar 3s linear infinite;
        }

        .card-3d-stage {
            perspective: 1000px;
            margin-bottom: 8px;
        }
        .pic-card-3d {
            background: linear-gradient(165deg, rgba(30,41,59,0.94) 0%, rgba(15,23,42,0.98) 100%);
            border: 1px solid rgba(99,102,241,0.38);
            border-top: 1px solid rgba(255,255,255,0.22);
            border-radius: 18px;
            overflow: hidden;
            transform-style: preserve-3d;
            transform: perspective(950px) rotateY(-2deg);
            box-shadow: 8px 14px 28px rgba(0,0,0,0.42), 0 0 18px rgba(79,70,229,0.16);
            transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.35s ease, border-color 0.35s ease;
            animation: flip3DIn 0.65s cubic-bezier(0.22, 1, 0.36, 1) both;
        }
        .pic-card-3d:hover {
            transform: perspective(950px) rotateY(0deg) translateY(-6px) scale(1.018);
            border-color: rgba(52,211,153,0.75);
            box-shadow: 0 20px 38px rgba(0,0,0,0.5), 0 0 26px rgba(16,185,129,0.28);
        }
        .pic-box { position: relative; width: 100%; height: 162px; background: #0f172a; overflow: hidden; }
        .pic-box img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.4s ease; }
        .pic-card-3d:hover .pic-box img { transform: scale(1.06); }
        .tag-tl {
            position: absolute; top: 10px; left: 10px; background: rgba(15,23,42,0.92);
            color: #fde047; border: 1px solid rgba(250,204,21,0.55);
            font-size: 11px; font-weight: 800; padding: 4px 9px; border-radius: 7px;
        }
        .tag-tr {
            position: absolute; top: 10px; right: 10px; background: linear-gradient(90deg, #10b981, #059669);
            color: #ffffff; font-size: 11px; font-weight: 800; padding: 4px 9px; border-radius: 7px;
        }
        .pic-body { padding: 14px 15px; }
        .pic-title { color: #ffffff; font-size: 16.5px; font-weight: 700; line-height: 1.36; margin-bottom: 5px; }
        .pic-desc { color: #cbd5e1; font-size: 13.5px; line-height: 1.45; }

        /* AI Comparison Cards */
        .verdict-panel {
            background: rgba(79,70,229,0.2); border: 1px solid rgba(129,140,248,0.45);
            border-left: 5px solid #38bdf8; border-radius: 14px; padding: 15px 18px;
            margin: 14px 0 16px 0; font-size: 15.5px; line-height: 1.55; color: #f8fafc;
        }
        .ai-card {
            background: rgba(30,41,59,0.92); border: 1px solid rgba(148,163,184,0.35);
            border-radius: 16px; padding: 16px; margin-bottom: 12px;
            box-shadow: 0 10px 24px rgba(0,0,0,0.28);
        }
        .badge-v { background: linear-gradient(90deg, #4f46e5, #0ea5e9); color: #ffffff; font-size: 11px; font-weight: 700; padding: 4px 9px; border-radius: 6px; }
        .badge-m { background: rgba(16,185,129,0.22); color: #6ee7b7; font-size: 11px; font-weight: 700; padding: 4px 9px; border-radius: 6px; float: right; }
        .bar-bg { background: #0f172a; border-radius: 999px; height: 7px; width: 100%; margin: 8px 0 11px 0; overflow: hidden; }
        .bar-fill { background: linear-gradient(90deg, #4f46e5, #38bdf8, #10b981); height: 100%; border-radius: 999px; }
        .box-pro { background: rgba(16,185,129,0.16); border-left: 4px solid #10b981; padding: 9px 11px; border-radius: 8px; font-size: 14px; color: #f8fafc; margin-bottom: 8px; }
        .box-con { background: rgba(245,158,11,0.16); border-left: 4px solid #f59e0b; padding: 9px 11px; border-radius: 8px; font-size: 14px; color: #f8fafc; }

        .gate-box {
            background: linear-gradient(135deg, rgba(16,185,129,0.2), rgba(79,70,229,0.22));
            border: 1px solid rgba(52,211,153,0.55); border-radius: 15px; padding: 16px; margin-bottom: 12px;
        }
        .legal-box {
            background: rgba(30,41,59,0.9); border: 1px solid rgba(148,163,184,0.3);
            border-radius: 16px; padding: 20px; line-height: 1.65; font-size: 15px; color: #e2e8f0;
        }
        .kpi-tile {
            background: rgba(30,41,59,0.9); border: 1px solid rgba(148,163,184,0.3);
            border-radius: 14px; padding: 15px; text-align: center; margin-bottom: 12px;
        }

        /* Footer */
        .pro-footer {
            background: linear-gradient(180deg, rgba(15,23,42,0.95) 0%, rgba(6,9,19,0.98) 100%);
            border: 1px solid rgba(99,102,241,0.32);
            border-radius: 18px;
            padding: 24px 22px 16px 22px;
            margin-top: 28px;
            color: #cbd5e1;
            font-size: 13.5px;
        }
        .footer-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 20px;
            margin-bottom: 16px;
        }
        .footer-h { color: #ffffff; font-family: 'Outfit', sans-serif; font-size: 15.5px; font-weight: 700; margin-bottom: 8px; }
        .footer-bottom {
            border-top: 1px solid rgba(148,163,184,0.2);
            padding-top: 12px;
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
            font-size: 12.5px;
            color: #94a3b8;
        }
        </style>""",
        unsafe_allow_html=True,
    )


def render_pro_header(brand_name: str, user_badge: str):
    st.markdown(
        f"""
        <div class="pro-header">
            {get_shopping_brand_logo(brand_name)}
            <div class="header-badges">
                <span class="h-pill">🛍️ Verified AI Deals</span>
                <span class="h-user">{user_badge}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_pro_footer(brand_name: str):
    st.markdown(
        f"""
        <div class="pro-footer">
            <div class="footer-grid">
                <div>
                    <div style="margin-bottom:10px;">{get_shopping_brand_logo(brand_name)}</div>
                    <p style="margin:0;line-height:1.55;">
                        AI-powered shopping advisor & deal intelligence platform helping shoppers compare products, verify links, and unlock verified store offers.
                    </p>
                </div>
                <div>
                    <div class="footer-h">🛡️ Security & Privacy (DPDP)</div>
                    <p style="margin:0;line-height:1.55;">
                        • SHA-256 Encrypted User Passwords<br>
                        • Explicit Consent & Zero-Spam Policy<br>
                        • 1-Click Data Deletion Available Anytime
                    </p>
                </div>
                <div>
                    <div class="footer-h">⚖️ Affiliate & ASCI Disclosure</div>
                    <p style="margin:0;line-height:1.55;">
                        As an Amazon Associate, we earn from qualifying purchases. Product buttons redirect to official partner stores at zero extra cost to you.
                    </p>
                </div>
            </div>
            <div class="footer-bottom">
                <span>© {datetime.now().year} {brand_name}. All rights reserved.</span>
                <span>Powered by AI Deal Intelligence • India</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def hash_pwd(raw_pwd: str) -> str:
    return hashlib.sha256(raw_pwd.strip().encode("utf-8")).hexdigest()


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
        con.execute("CREATE SEQUENCE IF NOT EXISTS seq_wish START 1;")
        con.execute("CREATE TABLE IF NOT EXISTS settings (key VARCHAR PRIMARY KEY, value VARCHAR);")
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                email VARCHAR PRIMARY KEY, full_name VARCHAR, pwd_hash VARCHAR,
                amazon_tag VARCHAR, cuelinks_id VARCHAR, created_at TIMESTAMP
            );
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_leads'),
                creator_slug VARCHAR, contact VARCHAR, contact_type VARCHAR,
                target_budget VARCHAR, query VARCHAR, category VARCHAR,
                consent BOOLEAN, created_at TIMESTAMP
            );
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS wishlist (
                id INTEGER PRIMARY KEY DEFAULT nextval('seq_wish'),
                user_email VARCHAR, product_name VARCHAR, store VARCHAR,
                aff_url VARCHAR, created_at TIMESTAMP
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


def get_active_profile(base: dict) -> dict:
    user = st.session_state.get("logged_user")
    if user:
        return {
            "slug": user["email"],
            "brand_name": base.get("brand_name", "DealScout AI"),
            "amazon_tag": user.get("amazon_tag") or base.get("amazon_tag", "yourtag-21"),
            "cuelinks_id": user.get("cuelinks_id") or base.get("cuelinks_id", "123456"),
        }
    return {
        "slug": "guest",
        "brand_name": base.get("brand_name", "DealScout AI"),
        "amazon_tag": base.get("amazon_tag", "yourtag-21"),
        "cuelinks_id": base.get("cuelinks_id", "123456"),
    }


def make_aff_link(item: str, store: str, profile: dict, lead_id: int = 0) -> str:
    amz = profile.get("amazon_tag", "yourtag-21")
    cue = profile.get("cuelinks_id", "123456")
    slug = re.sub(r"[^a-zA-Z0-9]", "", profile.get("slug", "guest"))[:15]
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


def make_whatsapp_share_url(prod_name: str, aff_url: str) -> str:
    msg = f"Dekho yeh AI-Verified Deal: *{prod_name}*\nLatest Price aur Offers yahan check karein:\n{aff_url}"
    return f"https://api.whatsapp.com/send?text={quote(msg)}"


def save_to_wishlist(product_name: str, store: str, aff_url: str):
    user = st.session_state.get("logged_user")
    if not user:
        st.toast("⚠️ Wishlist mein save karne ke liye Login ID se sign in karein!")
        return
    with duckdb.connect(DB_PATH) as con:
        con.execute(
            "INSERT INTO wishlist (user_email, product_name, store, aff_url, created_at) VALUES (?,?,?,?,?)",
            [user["email"], product_name, store, aff_url, datetime.now()],
        )
    st.toast(f"❤️ '{product_name[:28]}' Wishlist mein save ho gaya!")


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
    Mode: "{mode}". Analyze this Indian shopping/gift/software input: "{query}"
    Rules:
    1. category: ECOMMERCE, SOFTWARE_SAAS, or FINANCE.
    2. verdict: 2-sentence clear Hinglish buying/gift advice.
    3. Recommend 3 best options in India. NEVER write exact prices or currency numbers.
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


def render_3d_pic_card(badge: str, store: str, title: str, desc: str, img_url: str, aff_url: str, btn_key: str, delay_sec: float = 0.0, allow_save: bool = False):
    final_img = img_url.strip() if img_url and img_url.strip() else FALLBACK_IMG
    st.markdown(
        f"""
        <div class="card-3d-stage">
            <div class="pic-card-3d" style="animation-delay:{delay_sec}s;">
                <div class="pic-box">
                    <img src="{final_img}" alt="{title}" onerror="this.onerror=null;this.src='{FALLBACK_IMG}';"/>
                    <span class="tag-tl">{badge}</span>
                    <span class="tag-tr">🛍️ {store}</span>
                </div>
                <div class="pic-body">
                    <div class="pic-title">{title}</div>
                    <div class="pic-desc">{desc}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if allow_save:
        b1, b2, b3 = st.columns([2.2, 1, 1])
        b1.link_button(f"🛒 Latest Price ({store})", aff_url, key=btn_key, use_container_width=True)
        if b2.button("❤️ Save", key=f"sv_{btn_key}", use_container_width=True):
            save_to_wishlist(title, store, aff_url)
        b3.link_button("📲 Share", make_whatsapp_share_url(title, aff_url), key=f"sh_{btn_key}", use_container_width=True)
    else:
        st.link_button(f"🛒 Check Latest Price ({store})", aff_url, key=btn_key, use_container_width=True)


def draw_side_ads(profile: dict, prefix: str = "side"):
    with duckdb.connect(DB_PATH) as con:
        ads = con.execute("SELECT id, badge, title, highlight, store, image_url, product_or_url FROM sidebar_ads ORDER BY id ASC").fetchall()

    st.markdown(
        '<div class="ads-3d-header"><b style="color:#38bdf8;font-size:15px;">✨ 3D SPOTLIGHT DEALS</b><br>'
        '<span style="font-size:12.5px;color:#e2e8f0;">Auto-flips every 20 seconds</span>'
        '<div class="pulse-line"></div></div>',
        unsafe_allow_html=True,
    )
    if not ads:
        return
    slot = int(time.time() // 20) + st.session_state.get("ad_shift", 0)
    picks = [ads[(slot + i) % len(ads)] for i in range(min(3, len(ads)))]
    for idx, ad in enumerate(picks):
        aid, badge, title, desc, store, img_url, link_or_q = ad
        url = make_aff_link(link_or_q, store, profile, 0)
        render_3d_pic_card(badge, store, title, desc, img_url, url, f"{prefix}_{aid}_{idx}_{slot}", delay_sec=idx * 0.14, allow_save=False)

    if st.button("🔄 Flip Next 3D Deals", key=f"nxt_{prefix}_{slot}", use_container_width=True):
        st.session_state.ad_shift = st.session_state.get("ad_shift", 0) + 1


if hasattr(st, "fragment"):
    @st.fragment(run_every=20)
    def rotating_ads_box(profile: dict, prefix: str = "side"):
        draw_side_ads(profile, prefix)
else:
    def rotating_ads_box(profile: dict, prefix: str = "side"):
        draw_side_ads(profile, prefix)


def render_privacy_policy_section():
    st.markdown(
        """
        <div class="legal-box">
            <h3 style="margin-top:0;color:#ffffff;">🛡️ Privacy Policy, Security & Legal Disclosures</h3>
            <p><b>1. Data We Collect (DPDP Act Compliance):</b> Hum sirf wahi contact details (Email, WhatsApp, ya Telegram) aur saved wishlist items collect karte hain jo aap khud explicit consent ke saath dete hain.</p>
            <p><b>2. Purpose of Data:</b> Aapka data sirf aapko verified store links aur price-drop alerts bhejne ke liye use hota hai. Hum aapka personal data kisi third-party broker ko nahi bechte.</p>
            <p><b>3. Account & Password Security:</b> Sabhi user aur creator login passwords <b>SHA-256 cryptographic hashing</b> ke saath store kiye jaate hain—plain-text passwords kabhi save nahi hote.</p>
            <p><b>4. Affiliate Disclosure (ASCI & Amazon Associates):</b> As an Amazon Associate, we earn from qualifying purchases. Is platform par maujood product links affiliate links hain; inke zariye kharidari karne par aapko koi extra charge nahi dena padta.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.subheader("🗑️ Erase My Data (DPDP Right to Erasure)")
    with st.form("erase_data_form"):
        del_contact = st.text_input("Apna Email, WhatsApp Number, ya Telegram Handle darj karein jise delete karna hai:")
        if st.form_submit_button("Permanently Delete My Records", type="primary"):
            if del_contact.strip():
                with duckdb.connect(DB_PATH) as con:
                    con.execute("DELETE FROM leads WHERE LOWER(contact) = ?", [del_contact.strip().lower()])
                    con.execute("DELETE FROM users WHERE LOWER(email) = ?", [del_contact.strip().lower()])
                    con.execute("DELETE FROM wishlist WHERE LOWER(user_email) = ?", [del_contact.strip().lower()])
                st.success("✅ Aapka data database se permanently delete kar diya gaya hai.")
            else:
                st.warning("Kripya apna contact detail darj karein.")


# ==========================================
# INITIALIZE APP & STATE
# ==========================================
inject_css()
init_db()
settings = get_settings()

for k, v in [
    ("logged_user", None),
    ("guest_mode", False),
    ("ai_res", None),
    ("last_q", ""),
    ("unlocked", False),
    ("lead_id", 0),
    ("admin_ok", False),
    ("active_model", MODELS[0]),
    ("promo", None),
    ("ad_shift", 0),
]:
    if k not in st.session_state:
        st.session_state[k] = v

profile = get_active_profile(settings)
brand_title = settings.get("brand_name", "DealScout AI")

# ==========================================
# FRONT GATE SCREEN (WHEN NOT LOGGED IN & NOT GUEST)
# ==========================================
if not st.session_state.logged_user and not st.session_state.guest_mode:
    render_pro_header(brand_title, "🔒 Member & Guest Portal")

    gate_left, gate_right = st.columns([1.85, 1.15], gap="large")
    with gate_left:
        st.markdown(
            """
            <div class="hero-card">
                <span class="pill-green">🛍️ Welcome to DealScout AI</span>
                <div class="hero-title">Kharidne Se Pehle AI Se Asli Sach Jaanein</div>
                <p class="hero-sub">
                    Apni Login ID se sign in karein aur paayein instant AI product comparison,
                    Link X-Ray check, Gift Builder, Personal Wishlist, aur Creator Affiliate Storefront.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab_login, tab_reg, tab_priv = st.tabs(["🔑 Login ID Se Kholein", "📝 Naya Account Banayein", "🛡️ Privacy & Policy"])

        with tab_login:
            with st.form("front_login_form"):
                l_email = st.text_input("Login ID (Email ya Username)", placeholder="e.g., rahul@gmail.com")
                l_pwd = st.text_input("Password", type="password", placeholder="Apna password darj karein")
                if st.form_submit_button("🔓 Sign In to DealScout AI", type="primary", use_container_width=True):
                    if not l_email.strip() or not l_pwd.strip():
                        st.error("Login ID aur Password dono zaroori hain.")
                    else:
                        with duckdb.connect(DB_PATH) as con:
                            u_row = con.execute(
                                "SELECT email, full_name, pwd_hash, amazon_tag, cuelinks_id FROM users WHERE LOWER(email) = ?",
                                [l_email.strip().lower()],
                            ).fetchone()
                        if u_row and u_row[2] == hash_pwd(l_pwd):
                            st.session_state.logged_user = {
                                "email": u_row[0],
                                "full_name": u_row[1],
                                "amazon_tag": u_row[3],
                                "cuelinks_id": u_row[4],
                            }
                            st.rerun()
                        else:
                            st.error("❌ Galat Login ID ya Password!")

        with tab_reg:
            with st.form("front_register_form"):
                r_name = st.text_input("Aapka Naam / Channel Name", placeholder="e.g., Rahul Sharma")
                r_email = st.text_input("Login ID (Email)", placeholder="e.g., rahul@gmail.com")
                r_pwd = st.text_input("Password Banayein (Min 6 characters)", type="password")
                r_amz = st.text_input("Amazon Associate Tag (Optional - Creators ke liye)", placeholder="e.g., rahul-21")
                r_consent = st.checkbox("Main Privacy Policy aur Terms se sahmat hoon.")
                if st.form_submit_button("✨ Account Banayein aur Enter Karein", type="primary", use_container_width=True):
                    if not r_name.strip() or not r_email.strip() or len(r_pwd.strip()) < 6 or not r_consent:
                        st.error("Naam, Email, kam se kam 6-digit Password aur Privacy consent zaroori hai.")
                    else:
                        with duckdb.connect(DB_PATH) as con:
                            con.execute(
                                "INSERT OR REPLACE INTO users VALUES (?,?,?,?,?,?)",
                                [r_email.strip().lower(), r_name.strip(), hash_pwd(r_pwd), r_amz.strip(), "", datetime.now()],
                            )
                        st.session_state.logged_user = {
                            "email": r_email.strip().lower(),
                            "full_name": r_name.strip(),
                            "amazon_tag": r_amz.strip(),
                            "cuelinks_id": "",
                        }
                        st.rerun()

        with tab_priv:
            render_privacy_policy_section()

        st.divider()
        if st.button("⚡ Bina Login Ke Guest Demo Dekhein (Continue as Guest)", use_container_width=True):
            st.session_state.guest_mode = True
            st.rerun()

    with gate_right:
        rotating_ads_box(profile, prefix="gate")

    render_pro_footer(brand_title)
    st.stop()


# ==========================================
# MAIN LOGGED-IN / GUEST WORKSPACE
# ==========================================
user_label = (
    f"👤 {st.session_state.logged_user['full_name']}"
    if st.session_state.logged_user
    else "👤 Guest Mode"
)
render_pro_header(brand_title, user_label)

if st.button("🚪 Exit / Switch Login ID"):
    st.session_state.logged_user = None
    st.session_state.guest_mode = False
    st.session_state.unlocked = False
    st.rerun()

tab_home, tab_account, tab_privacy, tab_admin = st.tabs(
    ["🛍️ AI Deal Finder", "❤️ Wishlist & Account", "🛡️ Privacy & Data", "🔐 Admin Panel"]
)

with tab_home:
    col_left, col_right = st.columns([2.15, 1.05], gap="large")
    with col_left:
        st.markdown(
            """
            <div class="hero-card">
                <span class="pill-green">🛍️ AI Shopping & Gift Intelligence</span>
                <div class="hero-title">Kharidne Se Pehle AI Se Asli Sach Jaanein</div>
                <p class="hero-sub">Apna budget aur zaroorat likhein, ya kisi bhi Amazon/Flipkart product ka link paste karke 5 second mein unbiased pros, cons aur best deals paayein.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        search_mode = st.radio(
            "Mode Chunein:",
            ["🔍 Best Product Dhoondhein", "🕵️ Link X-Ray (Sach Check)", "🎁 Gift & Setup Builder"],
            horizontal=True,
            label_visibility="collapsed",
        )
        if "Link X-Ray" in search_mode:
            placeholder_txt = "Amazon ya Flipkart product link yahan paste karein (https://...)"
        elif "Gift" in search_mode:
            placeholder_txt = "e.g., Birthday gift for 12 year old boy under 1000 OR YouTube studio setup..."
        else:
            placeholder_txt = "e.g., Best wireless mic under 1500 OR Baby jacket under 600..."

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
                        st.session_state.unlocked = bool(st.session_state.logged_user)
                    except Exception as e:
                        st.error(f"AI Busy: {e}")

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
                                <div style="color:#ffffff;font-size:17px;font-weight:700;margin:10px 0 5px 0;">{p.get("name","")}</div>
                                <div style="font-size:13.5px;color:#e2e8f0;">🏪 {p.get("store","Amazon")} • 🎯 {p.get("best_for","")}</div>
                                <div class="bar-bg"><div class="bar-fill" style="width:{ms}%;"></div></div>
                                <div class="box-pro">✅ <b>Pros:</b> {p.get("pros","")}</div>
                                <div class="box-con">⚠️ <b>Cons:</b> {p.get("cons","")}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

            if not st.session_state.unlocked:
                st.markdown('<div class="gate-box"><b style="font-size:17px;">🔒 Direct Deal Links & Price-Drop Alert Unlock Karein</b><br><span style="font-size:14.5px;color:#f8fafc;">Verified store buttons kholne aur price girne par alert paane ke liye apna contact darj karein:</span></div>', unsafe_allow_html=True)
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
                st.success("✅ Verified Deals Unlocked! Latest price check karein ya Wishlist mein save karein:")
                if st.session_state.last_q.strip().startswith("http"):
                    st.link_button("🎯 Open Your Searched Product Deal", make_aff_link(st.session_state.last_q, "Amazon", profile, st.session_state.lead_id), type="primary", use_container_width=True)
                if prods:
                    b_cols = st.columns(len(prods))
                    for i, p in enumerate(prods):
                        p_name = p.get("name", "Deal")
                        p_store = p.get("store", "Amazon")
                        aff_u = make_aff_link(p_name, p_store, profile, st.session_state.lead_id)
                        with b_cols[i]:
                            st.link_button(f"🛒 Latest Price: {p_name[:20]}", aff_u, use_container_width=True)
                            sub_b1, sub_b2 = st.columns(2)
                            if sub_b1.button("❤️ Save", key=f"ai_sv_{i}", use_container_width=True):
                                save_to_wishlist(p_name, p_store, aff_u)
                            sub_b2.link_button("📲 Share", make_whatsapp_share_url(p_name, aff_u), use_container_width=True)

                with duckdb.connect(DB_PATH) as con:
                    offers = con.execute("SELECT title, platform, affiliate_url, keyword_tag FROM hybrid_offers").fetchall()
                q_low = st.session_state.last_q.lower()
                for title, plat, url, tags in offers:
                    if any(t.strip().lower() in q_low for t in tags.split(",") if t.strip()):
                        sep = "&" if "?" in url else "?"
                        st.link_button(f"🚀 {title} ({plat})", f"{url}{sep}sub1={profile['slug']}_lead_{st.session_state.lead_id}", use_container_width=True)

        st.divider()
        st.subheader("🔥 Today's 3D Deals Showroom")
        cat_choice = st.radio("Category", ["All", "Gadgets", "Fashion", "Home"], horizontal=True, label_visibility="collapsed")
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
                            render_3d_pic_card(sbadge, sstore, stitle, sdesc, simg, make_aff_link(slink, sstore, profile, 0), f"show_{sid}_{cat_choice}", delay_sec=col_i * 0.12, allow_save=True)

    with col_right:
        rotating_ads_box(profile, prefix="main")

with tab_account:
    if not st.session_state.logged_user:
        st.info("Apni Wishlist aur personal Affiliate Tags manage karne ke liye upar 'Exit / Switch Login ID' dabakar Login ID se sign in karein.")
    else:
        u = st.session_state.logged_user
        st.subheader("❤️ My Saved Wishlist")
        with duckdb.connect(DB_PATH) as con:
            wish_rows = con.execute(
                "SELECT id, product_name, store, aff_url, created_at FROM wishlist WHERE user_email = ? ORDER BY created_at DESC",
                [u["email"]],
            ).fetchall()
        if not wish_rows:
            st.caption("Abhi aapki Wishlist khaali hai. AI Deal Finder ya Showroom se kisi bhi product par '❤️ Save' dabayein.")
        else:
            for wid, wname, wstore, wurl, _ in wish_rows:
                wc1, wc2, wc3 = st.columns([3, 1.5, 0.8])
                wc1.markdown(f"**{wname}** ({wstore})")
                wc2.link_button("🛒 Check Price", wurl, key=f"wb_{wid}", use_container_width=True)
                if wc3.button("🗑️", key=f"wd_{wid}", use_container_width=True):
                    with duckdb.connect(DB_PATH) as con:
                        con.execute("DELETE FROM wishlist WHERE id = ?", [wid])
                    st.rerun()

        st.divider()
        st.subheader("⚙️ My Creator Affiliate Tags")
        with st.form("user_aff_update"):
            u_name = st.text_input("Display Name", value=u.get("full_name", ""))
            u_amz = st.text_input("Mera Amazon Associate Tag", value=u.get("amazon_tag", ""), placeholder="e.g., yourtag-21")
            u_cue = st.text_input("Mera Cuelinks / EarnKaro ID", value=u.get("cuelinks_id", ""), placeholder="e.g., 123456")
            if st.form_submit_button("💾 Save My Affiliate Settings", type="primary", use_container_width=True):
                with duckdb.connect(DB_PATH) as con:
                    con.execute(
                        "UPDATE users SET full_name = ?, amazon_tag = ?, cuelinks_id = ? WHERE email = ?",
                        [u_name.strip(), u_amz.strip(), u_cue.strip(), u["email"]],
                    )
                st.session_state.logged_user["full_name"] = u_name.strip()
                st.session_state.logged_user["amazon_tag"] = u_amz.strip()
                st.session_state.logged_user["cuelinks_id"] = u_cue.strip()
                st.success("✅ Settings update ho gayi hain!")
                st.rerun()

with tab_privacy:
    render_privacy_policy_section()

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
        if st.button("🚪 Logout Admin"):
            st.session_state.admin_ok = False
            st.rerun()

        with duckdb.connect(DB_PATH) as con:
            leads_df = con.execute("SELECT * FROM leads ORDER BY created_at DESC").df()
            users_df = con.execute("SELECT email, full_name, amazon_tag, cuelinks_id, created_at FROM users ORDER BY created_at DESC").df()

        k1, k2, k3 = st.columns(3)
        k1.markdown(f'<div class="kpi-tile"><b style="font-size:24px;color:#34d399;">{len(leads_df)}</b><br><span style="font-size:12px;color:#e2e8f0;">TOTAL LEADS</span></div>', unsafe_allow_html=True)
        k2.markdown(f'<div class="kpi-tile"><b style="font-size:24px;color:#60a5fa;">{len(users_df)}</b><br><span style="font-size:12px;color:#e2e8f0;">REGISTERED USERS</span></div>', unsafe_allow_html=True)
        k3.markdown(f'<div class="kpi-tile"><b style="font-size:16px;color:#a5b4fc;">{st.session_state.active_model}</b><br><span style="font-size:12px;color:#e2e8f0;">ACTIVE AI MODEL</span></div>', unsafe_allow_html=True)

        t_crm, t_usr, t_ads, t_off, t_cfg, t_tg = st.tabs(["👥 Leads", "🧑‍💻 Users", "📢 3D Picture Ads", "💎 Offers", "⚙️ Settings", "🎬 Promo & Telegram"])

        with t_crm:
            st.dataframe(leads_df, use_container_width=True)
            if not leads_df.empty:
                st.download_button("📥 Download Leads CSV", leads_df.to_csv(index=False).encode("utf-8"), "leads.csv", "text/csv", use_container_width=True)

        with t_usr:
            st.dataframe(users_df, use_container_width=True)

        with t_ads:
            with st.form("add_ad"):
                acat = st.selectbox("Category", ["Gadgets", "Fashion", "Home"])
                ab = st.text_input("Badge", value="🔥 HOT DEAL")
                at = st.text_input("Product Title")
                ah = st.text_input("Short Highlight")
                ast_s = st.selectbox("Store", ["Amazon", "Flipkart", "Official Partner"])
                a_img_url = st.text_input("Product Image URL (Optional)")
                a_img_file = st.file_uploader("OR Upload Product Photo", type=["jpg", "jpeg", "png", "webp"])
                au = st.text_input("Product Keyword OR Direct URL")
                if st.form_submit_button("➕ Add 3D Picture Product", type="primary", use_container_width=True):
                    if at.strip() and au.strip():
                        final_pic = a_img_url.strip()
                        if a_img_file is not None:
                            b64 = base64.b64encode(a_img_file.getvalue()).decode("utf-8")
                            final_pic = f"data:{a_img_file.type};base64,{b64}"
                        with duckdb.connect(DB_PATH) as con:
                            con.execute("INSERT INTO sidebar_ads (category, badge, title, highlight, store, image_url, product_or_url) VALUES (?,?,?,?,?,?,?)", [acat, ab, at.strip(), ah.strip(), ast_s, final_pic, au.strip()])
                        st.success("✅ Added!")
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
                sa = st.text_input("Default Amazon Associate Tag", value=settings.get("amazon_tag", ""))
                sc = st.text_input("Default Cuelinks / EarnKaro ID", value=settings.get("cuelinks_id", ""))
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

render_pro_footer(brand_title)
# === END OF CODE ===
