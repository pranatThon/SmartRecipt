import json
import os

import google.generativeai as genai
import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from io import BytesIO

from database import (
    delete_all_receipts,
    delete_receipt,
    get_receipts_for_user,
    init_db,
    insert_receipt,
)


load_dotenv()
init_db()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

CATEGORY_OPTIONS = [
    "Food & Beverages",
    "Travel",
    "Office Supplies",
    "Utilities",
    "Software",
    "Equipment",
    "Other",
]
TAX_OPTIONS = ["Deductible", "Non-Deductible", "Review Needed"]
STATUS_OPTIONS = ["Verified", "Needs Review", "Rejected"]


def is_guest_user():
    return bool(st.session_state.get("is_guest", False)) or st.session_state.get("auth_mode") == "guest"


def current_user_id():
    return st.session_state.get("user_id")


def logout_user():
    for key in ["is_authenticated", "is_guest", "auth_mode", "user_id", "username"]:
        st.session_state.pop(key, None)

    st.session_state.page = "landing"
    st.query_params.clear()
    st.rerun()


def go_home():
    st.session_state.page = "landing"
    st.query_params.clear()
    st.rerun()


def remove_auth_ripples():
    components.html(
        """
        <script>
          if (window.parent.__taxaraRippleCleanup) {
            window.parent.__taxaraRippleCleanup();
          }

          const canvas = window.parent.document.getElementById("auth-ripple-canvas");
          if (canvas) {
            canvas.remove();
          }
        </script>
        """,
        height=0,
    )


def init_dashboard_state():
    defaults = {
        "verification_ready": False,
        "extracted_receipt": None,
        "last_saved_receipt_id": None,
        "active_receipt_upload": None,
        "ai_tax_deductible_suggestion": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def remember_uploaded_file(source_key):
    uploaded = st.session_state.get(source_key)
    if uploaded is not None:
        st.session_state.active_receipt_upload = source_key


def current_uploaded_file():
    active_key = st.session_state.get("active_receipt_upload")
    if active_key:
        return st.session_state.get(active_key)

    return st.session_state.get("sidebar_receipt_upload") or st.session_state.get(
        "main_receipt_upload"
    )


def upload_widget(key, label_visibility="visible"):
    return st.file_uploader(
        "Choose a receipt image or PDF",
        type=["jpg", "jpeg", "png", "pdf"],
        key=key,
        label_visibility=label_visibility,
        on_change=remember_uploaded_file,
        args=(key,),
    )


def clean_json_text(text):
    cleaned = text.strip()

    if cleaned.startswith("```json"):
        cleaned = cleaned.removeprefix("```json").strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```").strip()

    if cleaned.endswith("```"):
        cleaned = cleaned.removesuffix("```").strip()

    return cleaned


def normalize_receipt_data(data):
    category = data.get("category", "Other")
    if category not in CATEGORY_OPTIONS:
        category = "Other"

    tax_deductible = data.get("tax_deductible", "Review Needed")
    if tax_deductible not in TAX_OPTIONS:
        tax_deductible = "Review Needed"

    status = data.get("status", "Needs Review")
    if status not in STATUS_OPTIONS:
        status = "Needs Review"

    return {
        "date": str(data.get("date", "")),
        "store_name": str(data.get("store_name", "")),
        "items": str(data.get("items", "")),
        "category": category,
        "total_amount": float(data.get("total_amount", 0) or 0),
        "vat": float(data.get("vat", 0) or 0),
        "tax_deductible": tax_deductible,
        "status": status,
    }


def is_image_file(uploaded_file):
    if uploaded_file is None:
        return False

    return uploaded_file.name.lower().endswith((".jpg", ".jpeg", ".png"))


def analyze_receipt_image(uploaded_file):
    if uploaded_file is None:
        raise ValueError("No receipt image was uploaded.")

    if not is_image_file(uploaded_file):
        raise ValueError("Only JPG, JPEG, and PNG receipt images can be analyzed.")

    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is missing. Add it to your .env file.")

    genai.configure(api_key=GEMINI_API_KEY)

    uploaded_file.seek(0)
    image_bytes = uploaded_file.read()

    prompt = """
Analyze this Thai receipt. Extract the following fields and return ONLY a valid JSON object:
- "date": string (format YYYY-MM-DD)
- "store_name": string
- "items": string (summarize all items)
- "category": string (choose from: Food & Beverages, Travel, Office Supplies, Utilities, Software, Equipment, Other)
- "total_amount": float
- "vat": float
- "tax_deductible": string (choose from: Deductible, Non-Deductible, Review Needed)
- "status": string (always "Needs Review")

Rules for "tax_deductible":
Evaluate conservatively for a Thai SME/freelancer business expense.

Return "Deductible" only when the receipt clearly appears business-related and the expense category is normally used for business operations, such as:
- Office Supplies
- Software
- Equipment
- Utilities

Return "Review Needed" when:
- the receipt is Food & Beverages, entertainment, meeting, catering, or client-related
- the receipt is Travel, transport, hotel, fuel, or vehicle-related
- the receipt does not clearly show whether it was for business or personal use
- the document is unclear, incomplete, or not a full Tax Invoice / ใบกำกับภาษี
- VAT may or may not be claimable

Return "Non-Deductible" when:
- the receipt appears personal
- the expense is clearly unrelated to business
- the receipt is a personal gift, personal meal, fine, penalty, or non-business purchase

Important:
- Do not give tax/legal advice.
- If uncertain, choose "Review Needed".
- Return only valid JSON.
- Do not include markdown formatting like ```json.
"""

    try:
        model = genai.GenerativeModel("gemini-2.5-flash")
        response = model.generate_content(
            [
                prompt,
                {
                    "mime_type": uploaded_file.type or "image/jpeg",
                    "data": image_bytes,
                },
            ]
        )

        parsed_json = json.loads(clean_json_text(response.text))
        return normalize_receipt_data(parsed_json)

    except json.JSONDecodeError as exc:
        raise RuntimeError("Gemini response was not valid JSON. Please try again.") from exc
    except Exception as exc:
        raise RuntimeError(f"Gemini API request failed: {exc}") from exc


def load_verification_state(data):
    st.session_state.extracted_receipt = data
    st.session_state.verification_ready = True

    st.session_state.verify_date = data["date"]
    st.session_state.verify_store_name = data["store_name"]
    st.session_state.verify_items = data["items"]
    st.session_state.verify_category = data["category"]
    st.session_state.verify_total_amount = float(data["total_amount"])
    st.session_state.verify_vat = float(data["vat"])
    st.session_state.verify_tax_deductible = data["tax_deductible"]
    st.session_state.verify_status = data["status"]
    st.session_state.ai_tax_deductible_suggestion = data["tax_deductible"]


def show_tax_deductible_suggestion(tax_deductible):
    if tax_deductible == "Deductible":
        st.success("**System suggestion: this tax can be deductible.** You can still change the choice below.")
    elif tax_deductible == "Non-Deductible":
        st.warning("**System suggestion: this tax is likely non-deductible.** You can still change the choice below.")
    else:
        st.info("**System suggestion: this tax needs review.** Please choose the final answer below.")


def render_styles():
    st.markdown(
        """
        <style>
          @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;700&family=Syne:wght@600;700;800&family=Inter:wght@400;500;600&display=swap');

          #MainMenu, header, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
            display: none !important;
          }

          .stApp {
            background:
              radial-gradient(circle at 24% 8%, rgba(124,58,237,0.28), transparent 32%),
              radial-gradient(circle at 86% 20%, rgba(59,130,246,0.18), transparent 30%),
              linear-gradient(180deg, #030305 0%, #080810 42%, #050509 100%) !important;
            color: #f4f4f5 !important;
            font-family: 'DM Sans', sans-serif;
          }

          .stApp::before {
            content: "";
            position: fixed;
            inset: 0;
            pointer-events: none;
            background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 512 512' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.72' numOctaves='4'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='1'/%3E%3C/svg%3E");
            opacity: 0.035;
            z-index: 0;
          }

          [data-testid="stMainBlockContainer"] {
            max-width: 1220px !important;
            padding: 36px 46px 52px !important;
          }

          section[data-testid="stSidebar"] {
            display: block !important;
            visibility: visible !important;
            background: rgba(3,3,5,0.92) !important;
            border-right: 1px solid rgba(139,92,246,0.18) !important;
          }

          [data-testid="stSidebarCollapsedControl"] {
            display: flex !important;
            visibility: visible !important;
          }

          section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
            padding-top: 28px;
          }

          h1, h2, h3 {
            font-family: 'Syne', sans-serif !important;
            letter-spacing: 0 !important;
          }

          h1 {
            font-size: clamp(2.4rem, 5vw, 4.6rem) !important;
            line-height: 1.02 !important;
            margin: 0 !important;
            background: linear-gradient(160deg, #ffffff 0%, #e0e7ff 32%, #c4b5fd 68%, #93c5fd 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
          }

          .stButton > button,
          .stDownloadButton > button {
            min-height: 44px;
            border-radius: 999px !important;
            border: 1px solid rgba(139,92,246,0.38) !important;
            background: rgba(139,92,246,0.12) !important;
            color: #e9d5ff !important;
            font-weight: 600 !important;
          }

          .stButton > button:hover,
          .stDownloadButton > button:hover {
            background: rgba(139,92,246,0.2) !important;
            color: #ffffff !important;
          }

          .stButton > button[kind="primary"] {
            border: none !important;
            background: linear-gradient(135deg, #7c3aed 0%, #4f46e5 52%, #3b82f6 100%) !important;
            color: #ffffff !important;
            box-shadow: 0 16px 42px rgba(79,70,229,0.34) !important;
          }

          .stFileUploader [data-testid="stFileUploaderDropzone"] {
            background: rgba(255,255,255,0.035) !important;
            border: 1px dashed rgba(167,139,250,0.46) !important;
            border-radius: 18px !important;
            min-height: 132px;
          }

          [data-testid="stMetric"] {
            padding: 18px;
            border-radius: 8px;
            border: 1px solid rgba(255,255,255,0.08);
            background: rgba(255,255,255,0.035);
          }

          .hero-panel,
          .panel,
          .step-card {
            border-radius: 8px;
            border: 1px solid rgba(255,255,255,0.08);
            background: rgba(255,255,255,0.04);
          }

          .hero-panel {
            padding: clamp(28px, 5vw, 46px);
            margin-bottom: 28px;
            background:
              linear-gradient(135deg, rgba(255,255,255,0.072), rgba(255,255,255,0.026)),
              radial-gradient(circle at 82% 12%, rgba(124,58,237,0.34), transparent 36%);
          }

          .eyebrow {
            display: inline-flex;
            gap: 8px;
            align-items: center;
            margin-bottom: 22px;
            padding: 7px 14px;
            border-radius: 999px;
            border: 1px solid rgba(139,92,246,0.36);
            background: rgba(139,92,246,0.12);
            color: #c4b5fd;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
          }

          .eyebrow-dot {
            width: 7px;
            height: 7px;
            border-radius: 999px;
            background: #7c3aed;
            box-shadow: 0 0 10px #7c3aed;
          }

          .hero-copy,
          .panel-copy,
          .step-card p {
            color: rgba(203,213,225,0.72);
            line-height: 1.6;
          }

          .panel {
            padding: 24px;
            margin: 10px 0 26px;
          }

          .panel-title,
          .section-title {
            font-family: 'Syne', sans-serif;
            font-weight: 700;
            color: #f8fafc;
          }

          div[data-testid="stDataFrame"] {
            border-radius: 8px;
            overflow: hidden;
            border: 1px solid rgba(255,255,255,0.08);
          }

          @media (max-width: 760px) {
            [data-testid="stMainBlockContainer"] {
              padding: 24px 18px 40px !important;
            }
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar():
    st.markdown("### Taxara")
    st.caption("Smart receipt and tax workspace")

    username = st.session_state.get("username", "Guest")
    auth_mode = "Guest mode" if is_guest_user() else "Signed in"
    st.info(f"{auth_mode}: {username}")

    st.button("Back to landing", on_click=go_home, use_container_width=True)
    st.button("Log out", on_click=logout_user, use_container_width=True)
    st.divider()

    st.markdown("**Upload receipt**")
    upload_widget("sidebar_receipt_upload", label_visibility="collapsed")

    analyze_btn = st.button(
        "Analyze receipt",
        type="primary",
        use_container_width=True,
        key="sidebar_analyze",
    )

    return analyze_btn


def render_top_nav():
    _, back_col = st.columns([0.78, 0.22])
    with back_col:
        st.button("Back to landing", on_click=go_home, use_container_width=True)


def render_hero(uploaded_file):
    upload_status = "Ready for receipt upload"
    if uploaded_file is not None:
        upload_status = f"Loaded: {uploaded_file.name}"

    st.markdown(
        f"""
        <div class="hero-panel">
          <div class="eyebrow"><span class="eyebrow-dot"></span>{upload_status}</div>
          <h1>Receipt intelligence dashboard</h1>
          <p class="hero-copy">
            Scan receipts, verify AI extraction, save clean records, and review tax-ready analytics.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_receipt_viewer():
    st.markdown(
        """
        <div class="panel-title">Receipt image viewer</div>
        <p class="panel-copy">
          Upload a receipt image. JPG and PNG files render directly for verification.
        </p>
        """,
        unsafe_allow_html=True,
    )

    upload_widget("main_receipt_upload")
    uploaded_file = current_uploaded_file()

    if uploaded_file is None:
        st.info("Upload a receipt to preview it here.")
    elif is_image_file(uploaded_file):
        st.image(uploaded_file, caption=uploaded_file.name, use_container_width=True)
    else:
        st.warning("PDF upload is stored by Streamlit, but this Vision API flow supports JPG/PNG images only.")

    return uploaded_file


def render_verification_panel(uploaded_file, sidebar_analyze_clicked):
    st.markdown(
        """
        <div class="panel-title">Verification & correction</div>
        <p class="panel-copy">
          Analyze the uploaded receipt, then review and correct the extracted fields before saving.
        </p>
        """,
        unsafe_allow_html=True,
    )

    if is_guest_user():
        st.warning("Guest mode can analyze receipts, but saving to the database is disabled.")

    analyze_clicked = st.button(
        "Analyze Receipt",
        type="primary",
        use_container_width=True,
        key="main_analyze_receipt",
    )

    if analyze_clicked or sidebar_analyze_clicked:
        if uploaded_file is None:
            st.warning("Please upload a receipt image before analyzing.")
            return

        if not is_image_file(uploaded_file):
            st.warning("Please upload a JPG, JPEG, or PNG receipt image.")
            return

        with st.spinner("AI working: analyzing receipt image and extracting structured fields..."):
            try:
                extracted_data = analyze_receipt_image(uploaded_file)
                load_verification_state(extracted_data)
                st.success(f"AI extraction ready for review. Source: {uploaded_file.name}")
            except Exception as exc:
                st.error(str(exc))
                return

    if st.session_state.get("last_saved_receipt_id"):
        st.success(f"Receipt #{st.session_state.last_saved_receipt_id} saved to database.")

    if not st.session_state.verification_ready:
        st.info("Click Analyze Receipt to generate editable verification fields.")
        return

    with st.form("receipt_verification_form"):
        verified_date = st.text_input("Date", key="verify_date")
        verified_store_name = st.text_input("Store Name", key="verify_store_name")
        verified_items = st.text_input("Items", key="verify_items")
        verified_category = st.selectbox("Category", CATEGORY_OPTIONS, key="verify_category")

        verified_total_amount = st.number_input(
            "Total Amount",
            min_value=0.0,
            step=1.0,
            format="%.2f",
            key="verify_total_amount",
        )

        verified_vat = st.number_input(
            "VAT",
            min_value=0.0,
            step=1.0,
            format="%.2f",
            key="verify_vat",
        )

        ai_suggestion = st.session_state.get(
            "ai_tax_deductible_suggestion",
            st.session_state.get("verify_tax_deductible", "Review Needed"),
        )
        show_tax_deductible_suggestion(ai_suggestion)

        verified_tax_deductible = st.selectbox(
            "Tax Deductible",
            TAX_OPTIONS,
            key="verify_tax_deductible",
        )

        verified_status = st.selectbox("Status", STATUS_OPTIONS, key="verify_status")
        submitted = st.form_submit_button("Save to Database", type="primary")

    if submitted:
        if is_guest_user():
            st.warning("Guest users cannot save data to the database. Please register an account.")
            return

        user_id = current_user_id()
        if user_id is None:
            st.error("Please log in again before saving receipts.")
            return

        receipt_id = insert_receipt(
            user_id=user_id,
            date=verified_date,
            store_name=verified_store_name,
            items=verified_items,
            category=verified_category,
            total_amount=verified_total_amount,
            vat=verified_vat,
            tax_deductible=verified_tax_deductible,
            status=verified_status,
        )

        st.session_state.last_saved_receipt_id = receipt_id
        st.session_state.verification_ready = False
        st.session_state.extracted_receipt = None
        st.session_state.ai_tax_deductible_suggestion = None
        st.success(f"Receipt #{receipt_id} saved successfully.")


def apply_history_filters(df, search_query, selected_categories):
    filtered_df = df.copy()

    if search_query:
        filtered_df = filtered_df[
            filtered_df["store_name"].fillna("").str.contains(search_query, case=False, na=False)
        ]

    if selected_categories:
        filtered_df = filtered_df[filtered_df["category"].isin(selected_categories)]

    return filtered_df


def render_analytics_metrics(filtered_df):
    total_expenses = filtered_df["total_amount"].sum() if not filtered_df.empty else 0.0
    total_vat = filtered_df["vat"].sum() if not filtered_df.empty else 0.0

    if filtered_df.empty:
        total_deductible = 0.0
    else:
        deductible_mask = (
            filtered_df["tax_deductible"]
            .fillna("")
            .astype(str)
            .str.lower()
            .eq("deductible")
        )
        total_deductible = filtered_df.loc[deductible_mask, "total_amount"].sum()

    metric_1, metric_2, metric_3 = st.columns(3)
    metric_1.metric("Total Expenses (All)", f"THB {total_expenses:,.2f}")
    metric_2.metric("Total Tax Deductible", f"THB {total_deductible:,.2f}")
    metric_3.metric("Total VAT", f"THB {total_vat:,.2f}")


def format_history_dataframe(df):
    if df.empty:
        return df

    display_df = df[
        [
            "id",
            "date",
            "store_name",
            "items",
            "category",
            "total_amount",
            "vat",
            "tax_deductible",
            "status",
        ]
    ].copy()

    return display_df.rename(
        columns={
            "id": "ID",
            "date": "Date",
            "store_name": "Store Name",
            "items": "Items",
            "category": "Category",
            "total_amount": "Total Amount",
            "vat": "VAT",
            "tax_deductible": "Tax Deductible",
            "status": "Status",
        }
    )


def render_category_chart(filtered_df):
    if filtered_df.empty:
        st.info("No chart data available for the current filters.")
        return

    chart_df = filtered_df.copy()
    chart_df["category"] = chart_df["category"].fillna("Uncategorized")

    category_totals = (
        chart_df.groupby("category", as_index=False)["total_amount"]
        .sum()
        .sort_values("total_amount", ascending=False)
    )

    fig = px.pie(
        category_totals,
        names="category",
        values="total_amount",
        hole=0.42,
        color_discrete_sequence=["#7c3aed", "#3b82f6", "#10b981", "#f59e0b", "#ef4444"],
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#ffffff",
        margin=dict(t=24, r=24, b=24, l=24),
        legend=dict(font=dict(color="#cbd5e1")),
    )

    fig.update_traces(
        textfont_color="#ffffff",
        marker=dict(line=dict(color="#09090b", width=2)),
    )

    st.plotly_chart(fig, use_container_width=True)


def render_delete_controls(filtered_receipts):
    if filtered_receipts.empty:
        return

    st.markdown('<div class="section-title">Manage receipts</div>', unsafe_allow_html=True)

    with st.expander("Delete saved receipts", expanded=False):
        if is_guest_user():
            st.warning("Guest users cannot delete saved receipts. Please register an account.")
            return

        single_tab, all_tab = st.tabs(["Delete one", "Delete all"])

        with single_tab:
            st.caption("Select one receipt, review it, then confirm deletion. This action cannot be undone.")

            delete_options = {}
            for row in filtered_receipts.itertuples(index=False):
                amount = float(getattr(row, "total_amount", 0) or 0)
                label = f"{row.store_name} - {row.date} - THB {amount:,.2f}"
                delete_options[label] = int(row.id)

            selected_label = st.selectbox(
                "Receipt to delete",
                options=list(delete_options.keys()),
                key="delete_receipt_selection",
            )

            selected_id = delete_options[selected_label]
            selected_row = filtered_receipts[filtered_receipts["id"] == selected_id]

            if not selected_row.empty:
                row = selected_row.iloc[0]

                preview_1, preview_2, preview_3 = st.columns(3)
                preview_1.metric("Store", row["store_name"])
                preview_2.metric("Date", row["date"])
                preview_3.metric("Amount", f"THB {float(row['total_amount']):,.2f}")
                st.info(f"Category: {row['category']} | Status: {row['status']}")

            confirm_delete = st.checkbox(
                "I understand this will permanently delete this receipt.",
                key="confirm_delete_receipt",
            )

            delete_clicked = st.button(
                "Delete selected receipt",
                disabled=not confirm_delete,
                use_container_width=True,
                key="delete_receipt_button",
            )

            if delete_clicked:
                if delete_receipt(selected_id, current_user_id()):
                    st.success(f"Receipt #{selected_id} deleted.")
                    st.rerun()
                else:
                    st.error("Could not delete that receipt. It may have already been removed.")

        with all_tab:
            st.warning("This will permanently delete every receipt in your account, not just filtered receipts.")

            confirm_text = st.text_input(
                "Type DELETE ALL to confirm",
                key="delete_all_confirm_text",
            )

            delete_all_clicked = st.button(
                "Delete all receipts permanently",
                disabled=confirm_text != "DELETE ALL",
                use_container_width=True,
                key="delete_all_receipts_button",
            )

            if delete_all_clicked:
                deleted_count = delete_all_receipts(current_user_id())
                st.success(f"Deleted {deleted_count} receipt(s).")
                st.rerun()


def get_export_dataframe(filtered_df):
    export_df = format_history_dataframe(filtered_df)

    if export_df.empty:
        return export_df

    return export_df


def build_receipts_pdf(filtered_df):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("PDF export requires reportlab. Install it with: pip install reportlab") from exc

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    story = []

    total_expenses = filtered_df["total_amount"].sum() if not filtered_df.empty else 0.0
    total_vat = filtered_df["vat"].sum() if not filtered_df.empty else 0.0

    deductible_mask = (
        filtered_df["tax_deductible"]
        .fillna("")
        .astype(str)
        .str.lower()
        .eq("deductible")
    ) if not filtered_df.empty else []

    total_deductible = filtered_df.loc[deductible_mask, "total_amount"].sum() if not filtered_df.empty else 0.0

    story.append(Paragraph("Taxara Receipt Export", styles["Title"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Receipts exported: {len(filtered_df)}", styles["Normal"]))
    story.append(Paragraph(f"Total Expenses: THB {total_expenses:,.2f}", styles["Normal"]))
    story.append(Paragraph(f"Total Tax Deductible: THB {total_deductible:,.2f}", styles["Normal"]))
    story.append(Paragraph(f"Total VAT: THB {total_vat:,.2f}", styles["Normal"]))
    story.append(Spacer(1, 18))

    table_data = [["Date", "Store", "Category", "Amount", "VAT", "Tax"]]

    for row in filtered_df.itertuples(index=False):
        table_data.append(
            [
                str(row.date),
                str(row.store_name)[:28],
                str(row.category),
                f"THB {float(row.total_amount):,.2f}",
                f"THB {float(row.vat):,.2f}",
                str(row.tax_deductible),
            ]
        )

    table = Table(table_data, repeatRows=1, colWidths=[64, 132, 88, 78, 68, 82])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )

    story.append(table)
    doc.build(story)

    buffer.seek(0)
    return buffer.getvalue()


def render_export_controls(filtered_receipts):
    st.markdown('<div class="section-title">Export data</div>', unsafe_allow_html=True)

    if filtered_receipts.empty:
        st.info("No filtered receipts available to export.")
        return

    export_df = get_export_dataframe(filtered_receipts)

    csv_data = export_df.to_csv(index=False).encode("utf-8-sig")

    col_1, col_2 = st.columns(2)

    with col_1:
        st.download_button(
            label="Download filtered data as CSV",
            data=csv_data,
            file_name="Taxara_Filtered_Receipts.csv",
            mime="text/csv",
            use_container_width=True,
        )

    with col_2:
        try:
            pdf_data = build_receipts_pdf(filtered_receipts)
            st.download_button(
                label="Download filtered report as PDF",
                data=pdf_data,
                file_name="Taxara_Receipt_Report.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        except RuntimeError as exc:
            st.warning(str(exc))


def render_history_tab():
    st.markdown('<div class="section-title">Search & filter</div>', unsafe_allow_html=True)

    if is_guest_user():
        all_receipts = get_receipts_for_user(None)
    else:
        user_id = current_user_id()
        if user_id is None:
            st.error("Please log in again to view receipt history.")
            return

        all_receipts = get_receipts_for_user(user_id)

    filter_col_1, filter_col_2 = st.columns([0.5, 0.5])

    with filter_col_1:
        search_query = st.text_input(
            "Search by Store Name",
            placeholder="Example: Manee Food",
            key="history_store_search",
        )

    with filter_col_2:
        category_options = []
        if not all_receipts.empty:
            category_options = sorted(
                category
                for category in all_receipts["category"].dropna().unique()
                if str(category).strip()
            )

        selected_categories = st.multiselect(
            "Filter by Category",
            options=category_options,
            key="history_category_filter",
        )

    filtered_receipts = apply_history_filters(
        all_receipts,
        search_query,
        selected_categories,
    )

    st.markdown('<div class="section-title">Tax year dashboard</div>', unsafe_allow_html=True)
    render_analytics_metrics(filtered_receipts)

    st.markdown('<div class="section-title">Expense breakdown by category</div>', unsafe_allow_html=True)
    render_category_chart(filtered_receipts)

    render_export_controls(filtered_receipts)

    st.markdown('<div class="section-title">Receipt history</div>', unsafe_allow_html=True)

    if filtered_receipts.empty:
        st.info("No receipts found for the current filters.")
    else:
        st.dataframe(
            format_history_dataframe(filtered_receipts),
            use_container_width=True,
            hide_index=True,
        )
        render_delete_controls(filtered_receipts)


def show_page():
    init_dashboard_state()
    render_styles()
    remove_auth_ripples()

    with st.sidebar:
        sidebar_analyze_clicked = render_sidebar()

    uploaded_file = current_uploaded_file()

    render_top_nav()
    render_hero(uploaded_file)

    scanner_tab, history_tab = st.tabs(["Scanner & Verification", "History & Analytics"])

    with scanner_tab:
        left_col, right_col = st.columns([0.48, 0.52], gap="large")

        with left_col:
            uploaded_file = render_receipt_viewer()

        with right_col:
            render_verification_panel(uploaded_file, sidebar_analyze_clicked)

    with history_tab:
        render_history_tab()