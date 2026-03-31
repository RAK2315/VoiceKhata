"""
VoiceKhata — Main Streamlit App
Run: streamlit run app.py
"""
import os
import sys
from dotenv import load_dotenv
load_dotenv()  # loads .env automatically
import streamlit as st
from datetime import date, datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

# ── Path setup ──────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(__file__))

from db.ledger import (
    init_db, insert_entry, insert_entries_bulk,
    get_all_entries, get_entries_by_date_range,
    get_monthly_summary, get_category_breakdown,
    get_daily_totals, delete_entry, get_health_score_data
)
from ai.extractor import extract_entries, extract_entries_mock
from data.paytm_parser import parse_paytm_csv
from reports.gst_pdf import generate_gst_pdf
from utils.health_score import compute_score
from utils.categories import CATEGORIES, check_anomalies

# ── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="VoiceKhata",
    page_icon="📒",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');

  html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

  .main { background: #0D1B2A; }
  .block-container { background: #0D1B2A; }
  section[data-testid="stSidebar"] { background: #0D1B2A; }
  .stApp { background: #0D1B2A; }

  .metric-card {
    background: white;
    border-radius: 12px;
    padding: 20px 24px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    border-left: 4px solid #00C9A7;
    margin-bottom: 12px;
  }
  .metric-card.expense { border-left-color: #F4A225; }
  .metric-card.profit  { border-left-color: #0D1B2A; }

  .metric-val  { font-size: 2rem; font-weight: 700; color: #0D1B2A; }
  .metric-lbl  { font-size: 0.82rem; color: #8EA4B8; font-weight: 600;
                 text-transform: uppercase; letter-spacing: 0.05em; }

  .score-ring  { text-align: center; padding: 20px; }
  .score-num   { font-size: 3.5rem; font-weight: 700; }
  .score-lbl   { font-size: 0.9rem; color: #8EA4B8; }

  .alert-box {
    background: #FFF3CD; border-left: 4px solid #F4A225;
    border-radius: 8px; padding: 12px 16px; margin: 8px 0;
    font-size: 0.95rem;
  }
  .success-box {
    background: #D4EDDA; border-left: 4px solid #00C9A7;
    border-radius: 8px; padding: 12px 16px; margin: 8px 0;
  }
  .entry-tag {
    display: inline-block; padding: 2px 10px; border-radius: 20px;
    font-size: 0.75rem; font-weight: 600;
  }
  .tag-income  { background: #D4EDDA; color: #155724; }
  .tag-expense { background: #FFE4B5; color: #8B4513; }

  div[data-testid="stButton"] button {
    background: #0D1B2A; color: white; border-radius: 8px;
    border: none; font-weight: 600; padding: 8px 20px;
  }
  div[data-testid="stButton"] button:hover { background: #253C57; }

  .sidebar-logo {
    font-size: 1.6rem; font-weight: 700; color: #0D1B2A;
    padding: 8px 0 4px;
  }
  .sidebar-tag { font-size: 0.78rem; color: #8EA4B8; margin-bottom: 16px; }

  .hindi-insight {
    background: #0D1B2A; color: #F4A225;
    border-radius: 10px; padding: 14px 18px;
    font-size: 1.05rem; font-weight: 600; margin: 12px 0;
  }
</style>
""", unsafe_allow_html=True)

# ── Init ────────────────────────────────────────────────────────────────────
init_db()

if "api_key" not in st.session_state:
    st.session_state.api_key = os.environ.get("GROK_API_KEY", "")
if "use_mock" not in st.session_state:
    st.session_state.use_mock = False
if "last_transcript" not in st.session_state:
    st.session_state.last_transcript = ""
if "last_entries" not in st.session_state:
    st.session_state.last_entries = []

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="sidebar-logo">📒 VoiceKhata</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-tag">Bol ke likho — AI bookkeeping for India</div>',
                unsafe_allow_html=True)
    st.divider()

    page = st.radio(
        "Navigate",
        ["🎙️ Voice Entry", "📊 Dashboard", "💳 Paytm Import",
         "🏅 Health Score", "🤝 Co-op Ledger", "📄 GST Report"],
        label_visibility="collapsed"
    )

    st.divider()
    with st.expander("⚙️ Settings"):
        vendor_name = st.text_input("Vendor Name", value="Ramesh Chai Stall")
        api_key = st.text_input("Grok API Key", type="password",
                                value=st.session_state.api_key,
                                placeholder="Get key at console.x.ai")
        if api_key:
            st.session_state.api_key = api_key

        use_mock = st.toggle("Demo mode (no API / mic needed)",
                             value=st.session_state.use_mock)
        st.session_state.use_mock = use_mock

        if use_mock:
            st.success("✓ Demo mode — using pre-built responses")

    st.divider()
    st.caption("🔒 All data stored locally. No cloud needed.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Voice Entry
# ════════════════════════════════════════════════════════════════════════════
if "Voice Entry" in page:
    st.title("🎙️ Voice Entry")
    st.markdown("**Speak your sales and expenses in Hindi, Hinglish, or English.**")

    # Example phrases
    with st.expander("💡 Example phrases (click to expand)"):
        st.markdown("""
        - *"Aaj 200 chai beci, 40 rupaye each, 2 kg milk kharida 100 mein"*
        - *"150 samose bece 30 rupaye plate, bijli ka bill 850 bhara"*
        - *"Today I sold 80 plates of poha at 40 rupees, bought flour 5 kg for 200"*
        - *"Kal atta 10 kg liya 450 mein, helper ko 300 diye"*
        """)

    col1, col2 = st.columns([1, 1])


    with col1:
        st.subheader("Input")

        tab_voice, tab_type = st.tabs(["🎤 Record Audio", "⌨️ Type Text"])

        with tab_voice:
            if st.session_state.use_mock:
                st.info("Demo mode: click below to simulate a voice entry.")
                duration = 5
            else:
                duration = st.slider("Recording duration (seconds)", 3, 15, 7)

            if st.button("🔴 Start Recording", use_container_width=True):
                if st.session_state.use_mock:
                    transcript = "aaj 200 chai beci 40 rupaye each, 2 kg milk kharida 100 mein, aur 50 samose bece 30 rupaye plate"
                    st.session_state.last_transcript = transcript
                    st.success(f"✓ Transcript (demo): {transcript}")
                else:
                    with st.spinner(f"Recording for {duration}s... speak now 🎤"):
                        try:
                            from audio.recorder import record_audio
                            audio_path = record_audio(duration)
                        except Exception as e:
                            st.error(f"Mic error: {e}")
                            audio_path = None

                    if audio_path:
                        with st.spinner("Transcribing with Whisper..."):
                            try:
                                from audio.transcriber import transcribe
                                result = transcribe(audio_path)
                                transcript = result["text"]
                                st.session_state.last_transcript = transcript
                                st.success(f"✓ Transcript: {transcript}")
                            except Exception as e:
                                st.error(f"Transcription error: {e}")

        with tab_type:
            typed = st.text_area(
                "Type your entry in Hindi / Hinglish / English:",
                placeholder="e.g. aaj 150 chai beci 35 rupaye each...",
                height=100
            )
            if st.button("Process Text", use_container_width=True):
                if typed.strip():
                    st.session_state.last_transcript = typed.strip()
                else:
                    st.warning("Please type something first.")

        # Upload audio file
        st.markdown("**Or upload an audio file:**")
        uploaded_audio = st.file_uploader("Upload WAV/MP3", type=["wav", "mp3", "m4a"])
        if uploaded_audio and st.button("Transcribe Uploaded File"):
            with st.spinner("Transcribing..."):
                try:
                    from audio.recorder import save_uploaded_audio
                    from audio.transcriber import transcribe
                    path = save_uploaded_audio(uploaded_audio)
                    result = transcribe(path)
                    st.session_state.last_transcript = result["text"]
                    st.success(f"✓ {result['text']}")
                except Exception as e:
                    st.error(f"Error: {e}")

    with col2:
        st.subheader("AI Extraction")
        if not st.session_state.last_transcript:
            st.info("👈 Record or type something first, then extract here.")
        if st.session_state.last_transcript:
            st.markdown(f"**Transcript:** _{st.session_state.last_transcript}_")

            if st.button("⚡ Extract Entries with AI", use_container_width=True,
                         type="primary"):
                with st.spinner("Gemini is reading your entry..."):
                    try:
                        if st.session_state.use_mock or not st.session_state.api_key:
                            result = extract_entries_mock(st.session_state.last_transcript)
                        else:
                            result = extract_entries(
                                st.session_state.last_transcript,
                                st.session_state.api_key
                            )
                        st.session_state.last_entries = result.get("entries", [])
                        conf = result.get("confidence", "high")
                        if conf == "low":
                            st.warning("⚠️ Low confidence — please review entries below.")
                        else:
                            st.success(f"✓ Extracted {len(st.session_state.last_entries)} entries")
                    except Exception as e:
                        st.error(f"Extraction error: {e}")
                        if not st.session_state.api_key:
                            st.info("Tip: Add your Gemini API key in Settings, or enable Demo mode.")

    # ── Extracted entries review & save ─────────────────────────────────────
    if st.session_state.last_entries:
        st.divider()
        st.subheader("📋 Review & Save Entries")

        entries_to_save = []
        for i, entry in enumerate(st.session_state.last_entries):
            with st.container():
                c1, c2, c3, c4, c5, c6 = st.columns([1.5, 1.2, 1, 0.8, 1, 0.5])
                type_val = c1.selectbox("Type", ["income", "expense"],
                                        index=0 if entry["type"] == "income" else 1,
                                        key=f"type_{i}")
                item_val = c2.text_input("Item", value=entry.get("item", ""),
                                         key=f"item_{i}")
                amt_val  = c3.number_input("Amount (₹)", value=float(entry.get("amount", 0)),
                                           key=f"amt_{i}", min_value=0.0)
                qty_val  = c4.text_input("Qty", value=str(entry.get("quantity") or ""),
                                          key=f"qty_{i}")
                cat_val  = c5.selectbox("Category", list(CATEGORIES.keys()),
                                         index=list(CATEGORIES.keys()).index(entry.get("category","other_income"))
                                         if entry.get("category") in CATEGORIES else 0,
                                         key=f"cat_{i}")
                keep     = c6.checkbox("✓", value=True, key=f"keep_{i}")

                if keep:
                    entries_to_save.append({
                        "date": entry.get("date", date.today().isoformat()),
                        "type": type_val, "item": item_val,
                        "quantity": float(qty_val) if qty_val else None,
                        "unit": entry.get("unit"),
                        "amount": amt_val, "category": cat_val,
                        "source": "voice",
                        "raw_text": st.session_state.last_transcript,
                    })

        if st.button("💾 Save All Checked Entries", type="primary"):
            if entries_to_save:
                insert_entries_bulk(entries_to_save)
                st.success(f"✅ Saved {len(entries_to_save)} entries to ledger!")
                st.session_state.last_entries = []
                st.session_state.last_transcript = ""
                st.balloons()
            else:
                st.warning("No entries selected.")

    # ── Manual entry fallback ────────────────────────────────────────────────
    with st.expander("✏️ Add Entry Manually"):
        mc1, mc2, mc3, mc4, mc5 = st.columns([1, 1.5, 1, 1, 1])
        m_date = mc1.date_input("Date", value=date.today())
        m_type = mc2.selectbox("Type", ["income", "expense"])
        m_item = mc3.text_input("Item")
        m_amt  = mc4.number_input("Amount (₹)", min_value=0.0, step=10.0)
        m_cat  = mc5.selectbox("Category", list(CATEGORIES.keys()))

        if st.button("Add Manual Entry"):
            if m_item and m_amt > 0:
                insert_entry(m_date.isoformat(), m_type, m_item, None, None,
                             m_amt, m_cat, source="manual")
                st.success(f"✓ Added: {m_item} — ₹{m_amt}")
                st.rerun()
            else:
                st.warning("Please fill item and amount.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Dashboard
# ════════════════════════════════════════════════════════════════════════════
elif "Dashboard" in page:
    st.title("📊 Dashboard")

    today = date.today()
    year, month = today.year, today.month

    # ── Anomaly alerts ───────────────────────────────────────────────────────
    entries_30d = get_entries_by_date_range(
        (today - timedelta(days=30)).isoformat(), today.isoformat()
    )
    entries_today = [e for e in entries_30d if e["date"] == today.isoformat()]
    alerts = check_anomalies(entries_today, entries_30d)

    if alerts:
        for alert in alerts:
            st.markdown(f'<div class="alert-box">{alert}</div>', unsafe_allow_html=True)

    # ── Month selector ───────────────────────────────────────────────────────
    col_m, col_y, _ = st.columns([1, 1, 4])
    sel_month = col_m.selectbox("Month", range(1, 13), index=month - 1,
                                format_func=lambda m: date(2000, m, 1).strftime("%B"))
    sel_year  = col_y.selectbox("Year", [2024, 2025, 2026], index=[2024,2025,2026].index(year)
                                if year in [2024,2025,2026] else 2)

    summary = get_monthly_summary(sel_year, sel_month)
    income_total  = summary.get("income",  {}).get("total", 0) or 0
    expense_total = summary.get("expense", {}).get("total", 0) or 0
    net_profit    = income_total - expense_total

    # ── KPI cards ────────────────────────────────────────────────────────────
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-lbl">Total Income</div>
            <div class="metric-val" style="color:#00C9A7">₹{income_total:,.0f}</div>
        </div>""", unsafe_allow_html=True)
    with k2:
        st.markdown(f"""<div class="metric-card expense">
            <div class="metric-lbl">Total Expense</div>
            <div class="metric-val" style="color:#F4A225">₹{expense_total:,.0f}</div>
        </div>""", unsafe_allow_html=True)
    with k3:
        profit_color = "#00C9A7" if net_profit >= 0 else "#E05C5C"
        st.markdown(f"""<div class="metric-card profit">
            <div class="metric-lbl">Net Profit</div>
            <div class="metric-val" style="color:{profit_color}">₹{net_profit:,.0f}</div>
        </div>""", unsafe_allow_html=True)
    with k4:
        margin = round(net_profit / income_total * 100, 1) if income_total else 0
        st.markdown(f"""<div class="metric-card">
            <div class="metric-lbl">Profit Margin</div>
            <div class="metric-val">{margin}%</div>
        </div>""", unsafe_allow_html=True)

    # ── Hindi insight ────────────────────────────────────────────────────────
    month_name_hi = date(sel_year, sel_month, 1).strftime("%B")
    if income_total > 0:
        insight = f"📈 {month_name_hi} mein aapne ₹{income_total:,.0f} kamaye aur ₹{expense_total:,.0f} kharcha kiya — net ₹{net_profit:,.0f} bacha."
    else:
        insight = "📒 Is mahine abhi tak koi entry nahi. Pehli entry add karein!"
    st.markdown(f'<div class="hindi-insight">{insight}</div>', unsafe_allow_html=True)

    # ── Charts ────────────────────────────────────────────────────────────────
    ch1, ch2 = st.columns(2)

    with ch1:
        daily = get_daily_totals(sel_year, sel_month)
        if daily:
            df = pd.DataFrame(daily)
            df_income  = df[df["type"] == "income"].set_index("date")["total"]
            df_expense = df[df["type"] == "expense"].set_index("date")["total"]
            all_dates  = sorted(set(df["date"]))

            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=all_dates,
                y=[df_income.get(d, 0) for d in all_dates],
                name="Income", marker_color="#00C9A7"
            ))
            fig.add_trace(go.Bar(
                x=all_dates,
                y=[df_expense.get(d, 0) for d in all_dates],
                name="Expense", marker_color="#F4A225"
            ))
            fig.update_layout(
                title="Daily Income vs Expense",
                barmode="group", plot_bgcolor="white",
                paper_bgcolor="white", height=320,
                margin=dict(l=10, r=10, t=40, b=10),
                legend=dict(orientation="h", y=1.1),
                font=dict(family="Inter", color="#0D1B2A")
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No data for selected month.")

    with ch2:
        cats = get_category_breakdown(sel_year, sel_month)
        if cats:
            df_cat = pd.DataFrame(cats)
            df_exp = df_cat[df_cat["type"] == "expense"]
            if not df_exp.empty:
                fig2 = px.pie(
                    df_exp, values="total", names="category",
                    title="Expense Breakdown",
                    color_discrete_sequence=["#F4A225","#0D1B2A","#00C9A7",
                                              "#FFC85A","#253C57","#4DFFD8",
                                              "#E05C5C","#8EA4B8"]
                )
                fig2.update_layout(
                    height=320, paper_bgcolor="white",
                    margin=dict(l=10, r=10, t=40, b=10),
                    font=dict(family="Inter")
                )
                st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No category data for selected month.")

    # ── Recent entries table ─────────────────────────────────────────────────
    st.subheader("Recent Entries")
    entries = get_all_entries(limit=50)
    if entries:
        for e in entries[:20]:
            c1, c2, c3, c4, c5, c6 = st.columns([1.2, 2, 1, 1, 1.5, 0.5])
            c1.caption(e["date"])
            c2.write(e["item"])
            tag = "tag-income" if e["type"] == "income" else "tag-expense"
            label = "↑ Income" if e["type"] == "income" else "↓ Expense"
            c3.markdown(f'<span class="entry-tag {tag}">{label}</span>',
                        unsafe_allow_html=True)
            c4.write(f"₹{e['amount']:,.0f}")
            c5.caption(e["category"].replace("_", " ").title())
            if c6.button("🗑", key=f"del_{e['id']}"):
                delete_entry(e["id"])
                st.rerun()
    else:
        st.info("No entries yet. Go to Voice Entry to add your first!")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Paytm Import
# ════════════════════════════════════════════════════════════════════════════
elif "Paytm" in page:
    st.title("💳 Paytm CSV Import")
    st.markdown("Upload your Paytm transaction history — entries merge automatically into the ledger.")

    col1, col2 = st.columns([1.2, 1])

    with col1:
        uploaded = st.file_uploader("Upload Paytm CSV", type=["csv"])

        if uploaded:
            try:
                entries = parse_paytm_csv(uploaded)
                st.success(f"✓ Parsed {len(entries)} transactions")

                df_preview = pd.DataFrame(entries)[["date","item","type","amount","category"]]
                df_preview.columns = ["Date", "Description", "Type", "Amount (₹)", "Category"]
                st.dataframe(df_preview, use_container_width=True, height=300)

                if st.button("💾 Import All to Ledger", type="primary"):
                    insert_entries_bulk(entries)
                    st.success(f"✅ {len(entries)} transactions imported!")
                    st.balloons()
            except Exception as e:
                st.error(f"Parse error: {e}")
                st.info("Make sure your CSV has Date and Amount columns.")

    with col2:
        st.subheader("Don't have a CSV?")
        st.markdown("""
        **How to export from Paytm:**
        1. Open Paytm app → Passbook
        2. Tap ··· → Download Statement
        3. Select date range → Export CSV
        4. Upload the file here

        ---
        **For the demo**, use our sample CSV:
        """)
        sample_path = os.path.join(os.path.dirname(__file__),
                                   "sample_data", "paytm_sample.csv")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                st.download_button(
                    "⬇️ Download Sample Paytm CSV",
                    data=f.read(), file_name="paytm_sample.csv",
                    mime="text/csv"
                )
        else:
            if st.button("Generate Sample CSV"):
                from data.paytm_parser import generate_sample_csv
                os.makedirs(os.path.dirname(sample_path), exist_ok=True)
                generate_sample_csv(sample_path)
                st.success("Sample CSV generated!")
                st.rerun()


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Health Score
# ════════════════════════════════════════════════════════════════════════════
elif "Health" in page:
    st.title("🏅 Business Health Score")
    st.markdown("*Your khata becomes your credit profile.*")

    data = get_health_score_data()
    score_result = compute_score(data)

    score = score_result["score"]
    grade = score_result["grade"]
    color = score_result["color"]

    col1, col2 = st.columns([1, 1.6])

    with col1:
        # Gauge chart
        fig = go.Figure(go.Indicator(
            mode="gauge+number",
            value=score,
            domain={"x": [0, 1], "y": [0, 1]},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#8EA4B8"},
                "bar": {"color": color},
                "steps": [
                    {"range": [0, 40],  "color": "#FFE0E0"},
                    {"range": [40, 65], "color": "#FFF3E0"},
                    {"range": [65, 80], "color": "#E8F8F5"},
                    {"range": [80, 100],"color": "#D4EDDA"},
                ],
                "threshold": {
                    "line": {"color": "#F4A225", "width": 3},
                    "thickness": 0.75, "value": 65
                }
            },
            number={"suffix": "", "font": {"size": 48, "color": color}},
            title={"text": f"Grade: {grade}", "font": {"size": 20, "color": "#0D1B2A"}},
        ))
        fig.update_layout(
            height=280, paper_bgcolor="white",
            margin=dict(l=20, r=20, t=20, b=10),
            font=dict(family="Inter")
        )
        st.plotly_chart(fig, use_container_width=True)

        if score_result["loan_ready"]:
            st.markdown("""<div class="success-box">
                ✅ <b>Loan Ready!</b> Score ≥ 65 — eligible for Paytm Business Loan consideration.
            </div>""", unsafe_allow_html=True)
        else:
            pts_needed = 65 - score
            st.markdown(f"""<div class="alert-box">
                📈 Need {pts_needed} more points for loan eligibility.
                Keep logging daily to improve your score!
            </div>""", unsafe_allow_html=True)

    with col2:
        st.subheader("Score Breakdown")

        breakdown = score_result["breakdown"]
        metrics = [
            ("📅 Logging Consistency", breakdown["consistency"], 35,
             f"{data['logging_days']}/30 days logged"),
            ("📈 Revenue Trend",        breakdown["trend"], 25,
             f"₹{data['recent_revenue']:,.0f} vs ₹{data['prev_revenue']:,.0f} prev month"),
            ("💰 Expense Ratio",        breakdown["expense_ratio"], 25,
             f"₹{data['total_expense']:,.0f} expenses on ₹{data['recent_revenue']:,.0f} income"),
            ("📂 Category Diversity",   breakdown["diversity"], 15,
             f"{data['gst_categories']} categories tracked"),
        ]

        for label, pts, max_pts, detail in metrics:
            pct = pts / max_pts
            bar_color = "#00C9A7" if pct >= 0.7 else "#F4A225" if pct >= 0.4 else "#E05C5C"
            st.markdown(f"""
            <div style="margin-bottom:16px;">
              <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                <b>{label}</b>
                <span style="color:{bar_color}; font-weight:700">{pts}/{max_pts}</span>
              </div>
              <div style="background:#E0E8F0; border-radius:20px; height:10px;">
                <div style="background:{bar_color}; width:{pct*100:.0f}%; height:10px;
                     border-radius:20px;"></div>
              </div>
              <div style="font-size:0.78rem; color:#8EA4B8; margin-top:2px">{detail}</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown(f"""<div class="hindi-insight">
            💬 {score_result['advice']}
        </div>""", unsafe_allow_html=True)

        st.markdown("""
        ---
        **How this connects to Paytm loans:**
        This score mimics what Paytm's lending team evaluates:
        - Consistent bookkeeping = reliable borrower signal
        - Healthy revenue = repayment capacity
        - Low expense ratio = good margin management
        - Category diversity = GST-ready business
        """)


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Co-op Ledger
# ════════════════════════════════════════════════════════════════════════════
elif "Co-op" in page:
    st.title("🤝 Co-op Ledger")
    st.markdown("Split a shared purchase across multiple vendors automatically.")

    st.info("💡 **How it works:** 5 chai walas buy milk together from one supplier. "
            "One logs the purchase — the system splits the cost into each person's ledger.")

    with st.form("coop_form"):
        st.subheader("Log a Shared Purchase")
        fc1, fc2 = st.columns(2)
        item  = fc1.text_input("Item purchased", placeholder="e.g. milk, sugar, atta")
        total = fc2.number_input("Total Amount (₹)", min_value=0.0, step=10.0)

        st.markdown("**Vendors sharing this purchase:**")
        vendor_cols = st.columns(5)
        vendors = []
        for i, vc in enumerate(vendor_cols):
            v = vc.text_input(f"Vendor {i+1}", key=f"vendor_{i}",
                              placeholder=f"Name {i+1}")
            vendors.append(v)

        vendors = [v.strip() for v in vendors if v.strip()]
        cat = st.selectbox("Category", ["raw_material", "equipment", "transport",
                                         "utility", "other_expense"])
        submitted = st.form_submit_button("Split & Log", type="primary")

        if submitted:
            if not item or total <= 0 or len(vendors) < 2:
                st.error("Please fill item, amount, and at least 2 vendor names.")
            else:
                share = round(total / len(vendors), 2)
                # Log the total in current user's ledger
                insert_entry(
                    date.today().isoformat(), "expense", item,
                    None, None, total, cat, source="coop",
                    raw_text=f"coop:{','.join(vendors)}"
                )
                # Log splits for other vendors (as a reference record)
                from db.ledger import get_conn
                conn = get_conn()
                last_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                conn.close()
                from db.ledger import insert_coop_split
                for v in vendors:
                    insert_coop_split(last_id, v, share)

                st.success(f"✅ ₹{total:,.0f} split {len(vendors)} ways — ₹{share:,.0f} each")
                st.markdown("**Split summary:**")
                for v in vendors:
                    st.markdown(f"- **{v}**: ₹{share:,.2f}")
                st.balloons()

    # ── View existing splits ─────────────────────────────────────────────────
    st.divider()
    st.subheader("Existing Co-op Splits")
    from db.ledger import get_coop_splits
    splits = get_coop_splits()
    if splits:
        df_splits = pd.DataFrame(splits)[["date","item","vendor_name","share_amount","total_amount"]]
        df_splits.columns = ["Date", "Item", "Vendor", "Their Share (₹)", "Total (₹)"]
        st.dataframe(df_splits, use_container_width=True)
    else:
        st.info("No co-op splits recorded yet.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: GST Report
# ════════════════════════════════════════════════════════════════════════════
elif "GST" in page:
    st.title("📄 GST Summary Report")
    st.markdown("Generate a one-tap monthly GST summary PDF.")

    today = date.today()
    col1, col2, col3 = st.columns([1, 1, 2])
    sel_month = col1.selectbox("Month", range(1, 13), index=today.month - 1,
                               format_func=lambda m: date(2000, m, 1).strftime("%B"))
    sel_year  = col2.selectbox("Year", [2024, 2025, 2026],
                               index=[2024, 2025, 2026].index(today.year)
                               if today.year in [2024, 2025, 2026] else 2)

    if col3.button("🖨️ Generate GST PDF", type="primary"):
        with st.spinner("Generating PDF..."):
            all_entries = get_all_entries(limit=10000)
            vendor = "Ramesh Chai Stall"
            pdf_bytes = generate_gst_pdf(all_entries, vendor, sel_year, sel_month)

        month_name = date(sel_year, sel_month, 1).strftime("%B_%Y")
        st.download_button(
            label="⬇️ Download GST Summary PDF",
            data=pdf_bytes,
            file_name=f"VoiceKhata_GST_{month_name}.pdf",
            mime="application/pdf",
        )
        st.success("✅ PDF ready! Click above to download.")

    # ── Preview summary ──────────────────────────────────────────────────────
    st.subheader("Month Preview")
    summary = get_monthly_summary(sel_year, sel_month)
    income_total  = summary.get("income",  {}).get("total", 0) or 0
    expense_total = summary.get("expense", {}).get("total", 0) or 0
    gst_on_income = round(income_total * 0.05, 2)
    gst_on_expense = round(expense_total * 0.05, 2)
    net_gst = max(0, gst_on_income - gst_on_expense)

    g1, g2, g3 = st.columns(3)
    g1.metric("Taxable Income", f"₹{income_total:,.0f}")
    g2.metric("Taxable Expense", f"₹{expense_total:,.0f}")
    g3.metric("Approx. GST Payable", f"₹{net_gst:,.2f}",
              delta=f"Saved ₹{gst_on_expense:,.2f} input credit")

    cats = get_category_breakdown(sel_year, sel_month)
    if cats:
        df = pd.DataFrame(cats)
        df["gst_rate"] = df["category"].map(
            lambda c: f"{5}%" if "sales" in c or "material" in c
                      else f"{18}%" if c in ("utility","labour","rent","equipment")
                      else "5%"
        )
        df.columns = [c.replace("_", " ").title() for c in df.columns]
        st.dataframe(df, use_container_width=True)
