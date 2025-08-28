import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, date
from io import StringIO
import io

# -----------------------
# การตั้งค่าเริ่มต้นหน้าและธีม
# -----------------------
st.set_page_config(
    page_title="แอปคำนวณรายรับ-รายจ่าย",
    page_icon="💰",
    layout="wide",
)

# -----------------------
# สไตล์เล็กน้อยให้ดูสะอาดตา
# -----------------------
st.markdown(
    """
    <style>
        .kpi-card {
            border-radius: 16px; padding: 18px; background: #ffffff; 
            box-shadow: 0 4px 20px rgba(0,0,0,0.06); border: 1px solid rgba(0,0,0,0.06);
        }
        .muted { color: #6b7280; }
        .primary { color: #111827; }
        .section-title { font-weight: 700; font-size: 1.1rem; margin: 8px 0 2px; }
        .thin { font-weight: 300; }
        .pill { padding: 2px 10px; border-radius: 999px; font-size: 0.75rem; }
        .income { background:#ecfdf5; color:#065f46; }
        .expense { background:#fef2f2; color:#991b1b; }
        .tag { background:#f3f4f6; color:#374151; }
        .footer-note { color:#9ca3af; font-size: 0.85rem; }
        .stDownloadButton > button { border-radius: 12px; }
        .stButton > button { border-radius: 12px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------
# ฟังก์ชันช่วยเหลือ
# -----------------------
INCOME_CATEGORIES = [
    "เงินเดือน", "โบนัส", "ฟรีแลนซ์", "ดอกเบี้ย", "เงินปันผล", "อื่นๆ (รับ)"
]
EXPENSE_CATEGORIES = [
    "อาหาร/เครื่องดื่ม", "เดินทาง", "ที่พัก/ค่าบ้าน", "สาธารณูปโภค",
    "สุขภาพ", "บันเทิง", "ของใช้ส่วนตัว", "หนี้สิน/ผ่อนชำระ", "การศึกษา",
    "บริจาค/ของขวัญ", "อื่นๆ (จ่าย)"
]
PAYMENT_METHODS = ["เงินสด", "โอน/พร้อมเพย์", "บัตรเดบิต", "บัตรเครดิต", "อีวอลเล็ต"]

CSV_COLUMNS = ["วันที่", "ประเภทรายการ", "หมวดหมู่", "คำอธิบาย", "จำนวนเงิน", "ช่องทาง", "เดือน"]

@st.cache_data
def empty_df():
    return pd.DataFrame(columns=CSV_COLUMNS)

# เริ่มต้น session state
if "data" not in st.session_state:
    st.session_state.data = empty_df()

if "filter_month" not in st.session_state:
    st.session_state.filter_month = date.today().strftime("%Y-%m")

# -----------------------
# ส่วนหัว
# -----------------------
st.title("แอปคำนวณรายรับ-รายจ่ายสำหรับการจัดการการเงิน")
st.caption("บันทึก-สรุป-ดูกราฟ ครบในที่เดียว")

# -----------------------
# Sidebar Settings (ข้อ 2)
# -----------------------
st.sidebar.header("⚙️ การตั้งค่า")
budget = st.sidebar.text_input("งบประมาณรายเดือน (฿)")
saving_goal = st.sidebar.text_input("เป้าหมายการเก็บเงิน (฿)")

# -----------------------
# แถว KPIs สรุปยอด
# -----------------------
colA, colB, colC, colD = st.columns([1.2,1,1,1])

with colA:
    st.markdown("<div class='section-title'>เลือกเดือน</div>", unsafe_allow_html=True)
    months = sorted(
        list({(pd.to_datetime(d).strftime('%Y-%m')) for d in st.session_state.data["วันที่"].tolist()})
    ) if not st.session_state.data.empty else []
    default_month = st.session_state.filter_month
    current_month = date.today().strftime("%Y-%m")
    if current_month not in months:
        months.append(current_month)
    months = sorted(months)
    st.session_state.filter_month = st.selectbox(
        "เดือน (YYYY-MM)", 
        months, 
        index=months.index(default_month) if default_month in months else len(months)-1
    )

# ฟิลเตอร์ข้อมูลตามเดือน
df = st.session_state.data.copy()
if not df.empty:
    df = df[df["เดือน"] == st.session_state.filter_month]

income_total = float(df.loc[df["ประเภทรายการ"] == "รายรับ", "จำนวนเงิน"].sum())
expense_total = float(df.loc[df["ประเภทรายการ"] == "รายจ่าย", "จำนวนเงิน"].sum())
balance_total = income_total - expense_total

with colB:
    st.markdown("<div class='kpi-card'>", unsafe_allow_html=True)
    st.markdown("<div class='muted'>รายรับ</div>", unsafe_allow_html=True)
    st.subheader(f"฿{income_total:,.2f}")
    st.markdown("<span class='pill income'>รวมทั้งเดือน</span>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

with colC:
    st.markdown("<div class='kpi-card'>", unsafe_allow_html=True)
    st.markdown("<div class='muted'>รายจ่าย</div>", unsafe_allow_html=True)
    st.subheader(f"฿{expense_total:,.2f}")
    st.markdown("<span class='pill expense'>รวมทั้งเดือน</span>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

with colD:
    pill_class = "income" if balance_total >= 0 else "expense"
    st.markdown("<div class='kpi-card'>", unsafe_allow_html=True)
    st.markdown("<div class='muted'>คงเหลือ</div>", unsafe_allow_html=True)
    st.subheader(f"฿{balance_total:,.2f}")
    st.markdown(f"<span class='pill {pill_class}'>รายรับ - รายจ่าย</span>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------
# Progress Bar (ข้อ 7)
# -----------------------
try:
    saving_goal_num = float(saving_goal.replace(",", "")) if saving_goal else 0.0
except ValueError:
    saving_goal_num = 0.0

if saving_goal_num > 0:
    st.markdown("### 🎯 ความคืบหน้าเป้าหมาย")
    progress = balance_total / saving_goal_num
    progress = min(max(progress, 0.0), 1.0)
    st.progress(progress, text=f"{balance_total:,.0f} / {saving_goal_num:,.0f} บาท")

st.markdown("---")

# -----------------------
# แบบฟอร์มบันทึกรายการ
# -----------------------
left, right = st.columns([1.2,1])
with left:
    st.markdown("<div class='section-title'>เพิ่ม/แก้ไขรายการ</div>", unsafe_allow_html=True)

    # เก็บค่า type ใน session_state
    if "entry_type" not in st.session_state:
        st.session_state.entry_type = "รายจ่าย"

    # เลือกประเภทรายการ (อยู่นอกฟอร์ม จะได้เปลี่ยนหมวดหมู่ทันที)
    st.session_state.entry_type = st.radio("ประเภทรายการ", ["รายรับ", "รายจ่าย"], 
                                           horizontal=True, 
                                           index=0 if st.session_state.entry_type=="รายรับ" else 1)

    with st.form("add_form", clear_on_submit=True):
        c1, c2 = st.columns([1,1])
        _date = c1.date_input("วันที่", value=date.today(), format="DD/MM/YYYY")
        
        # หมวดหมู่ขึ้นกับประเภทที่เลือก
        if st.session_state.entry_type == "รายรับ":
            _cat = c2.selectbox("หมวดหมู่", INCOME_CATEGORIES, key="income_cat")
        else:
            _cat = c2.selectbox("หมวดหมู่", EXPENSE_CATEGORIES, key="expense_cat")

        d1, d2 = st.columns([2,1])
        _desc = d1.text_input("คำอธิบาย", placeholder="เช่น ข้าวกลางวัน / ค่าไฟ / โบนัส")
        _amount_str = d2.text_input("จำนวนเงิน (฿)", value="0.00")
        try:
            _amount = float(_amount_str.replace(",", ""))
        except ValueError:
            _amount = 0.0


        _method = st.selectbox("ช่องทางการจ่าย/รับ", PAYMENT_METHODS)

        submitted = st.form_submit_button("เพิ่มรายการ", use_container_width=True)
        if submitted:
            month_str = pd.to_datetime(_date).strftime("%Y-%m")
            new_row = pd.DataFrame(
                [[pd.to_datetime(_date).date(), st.session_state.entry_type, _cat, _desc, float(_amount), _method, month_str]], 
                columns=CSV_COLUMNS
            )
            st.session_state.data = pd.concat([st.session_state.data, new_row], ignore_index=True)
            st.success("บันทึกรายการแล้ว ✅")



    # ปุ่มล้างข้อมูลเดือนที่เลือก
    if st.button("ล้างรายการเฉพาะเดือนที่เลือก", use_container_width=True):
        if st.session_state.data.empty:
            st.info("ยังไม่มีข้อมูลให้ลบ")
        else:
            st.session_state.data = st.session_state.data[st.session_state.data["เดือน"] != st.session_state.filter_month]
            st.success("ล้างข้อมูลเดือนนี้แล้ว ✅")

# -----------------------
# กราฟรายวัน (ข้อ 4)
# -----------------------
if not df.empty:
    daily_income = df[df["ประเภทรายการ"]=="รายรับ"].groupby("วันที่")["จำนวนเงิน"].sum().reset_index(name="รายรับ")
    daily_expense = df[df["ประเภทรายการ"]=="รายจ่าย"].groupby("วันที่")["จำนวนเงิน"].sum().reset_index(name="รายจ่าย")

    daily_summary = pd.merge(daily_income, daily_expense, on="วันที่", how="outer").fillna(0)
    daily_summary = daily_summary.sort_values("วันที่")

    st.markdown("### 📈 กราฟรายวัน (รายรับ vs รายจ่าย)")
    st.line_chart(daily_summary.set_index("วันที่"))
