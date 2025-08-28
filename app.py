import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, date
from io import StringIO
import io
import plotly.express as px
import base64
from reportlab.platypus import SimpleDocTemplate, Table
from reportlab.lib.pagesizes import A4

# -----------------------
# การตั้งค่าเริ่มต้นหน้า
# -----------------------
st.set_page_config(
    page_title="แอปคำนวณรายรับ-รายจ่าย",
    page_icon="💰",
    layout="wide",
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

# -----------------------
# เริ่มต้น session state
# -----------------------
if "data" not in st.session_state:
    st.session_state.data = empty_df()

if "filter_month" not in st.session_state:
    st.session_state.filter_month = date.today().strftime("%Y-%m")

# -----------------------
# ส่วนหัว
# -----------------------
st.title("💰 แอปคำนวณรายรับ-รายจ่าย")
st.caption("บันทึก-สรุป-ดูกราฟ ครบในที่เดียว")

# -----------------------
# Sidebar Settings
# -----------------------
st.sidebar.header("⚙️ การตั้งค่า")
budget = st.sidebar.text_input("งบประมาณรายเดือน (฿)")
saving_goal = st.sidebar.text_input("เป้าหมายการเก็บเงิน (฿)")

# -----------------------
# ฟิลเตอร์ข้อมูลตามเดือน
# -----------------------
df = st.session_state.data.copy()
months = sorted(df["เดือน"].unique()) if not df.empty else []
current_month = date.today().strftime("%Y-%m")
if current_month not in months:
    months.append(current_month)
months = sorted(months)
st.session_state.filter_month = st.selectbox("เลือกเดือน (YYYY-MM)", months, index=months.index(current_month))
if not df.empty:
    df = df[df["เดือน"] == st.session_state.filter_month]

income_total = df[df["ประเภทรายการ"] == "รายรับ"]["จำนวนเงิน"].sum() if not df.empty else 0
expense_total = df[df["ประเภทรายการ"] == "รายจ่าย"]["จำนวนเงิน"].sum() if not df.empty else 0
balance_total = income_total - expense_total

# -----------------------
# สรุปยอดแบบการ์ด
# -----------------------
col1, col2, col3 = st.columns(3)
col1.metric("💵 รายรับรวม", f"฿{income_total:,.2f}")
col2.metric("💳 รายจ่ายรวม", f"฿{expense_total:,.2f}")
col3.metric("💰 คงเหลือ", f"฿{balance_total:,.2f}")

# -----------------------
# Progress Bar
# -----------------------
try:
    saving_goal_num = float(saving_goal.replace(",", "")) if saving_goal else 0
except:
    saving_goal_num = 0

if saving_goal_num > 0:
    st.markdown("### 🎯 ความคืบหน้าเป้าหมายการเก็บเงิน")
    progress = balance_total / saving_goal_num
    progress = min(max(progress, 0), 1)
    st.progress(progress, text=f"{balance_total:,.0f} / {saving_goal_num:,.0f} บาท")

st.markdown("---")

# -----------------------
# แบบฟอร์มบันทึกรายการ
# -----------------------
st.markdown("### ✍️ เพิ่ม/แก้ไขรายการ")
with st.form("add_form", clear_on_submit=True):
    c1, c2, c3 = st.columns([1,1,1])
    _date = c1.date_input("วันที่", value=date.today(), format="DD/MM/YYYY")
    _type = c2.radio("ประเภทรายการ", ["รายรับ", "รายจ่าย"], horizontal=True)

    # ✅ เลือกหมวดหมู่แบบ dynamic
    if _type == "รายรับ":
        categories = INCOME_CATEGORIES
    else:
        categories = EXPENSE_CATEGORIES

    _cat = c3.selectbox("หมวดหมู่", categories, key=f"cat_{_type}")

    d1, d2 = st.columns([2,1])
    _desc = d1.text_input("คำอธิบาย", placeholder="เช่น ค่าอาหาร / โบนัส")
    _amount_str = d2.text_input("จำนวนเงิน (฿)", value="0.00")
    try:
        _amount = float(_amount_str.replace(",", ""))
    except:
        _amount = 0.0

    _method = st.selectbox("ช่องทางการจ่าย/รับ", PAYMENT_METHODS)

    submitted = st.form_submit_button("เพิ่มรายการ")
    if submitted and _amount > 0:
        month_str = pd.to_datetime(_date).strftime("%Y-%m")
        new_row = pd.DataFrame(
            [[pd.to_datetime(_date).date(), _type, _cat, _desc, _amount, _method, month_str]],
            columns=CSV_COLUMNS
        )
        st.session_state.data = pd.concat([st.session_state.data, new_row], ignore_index=True)
        st.success("บันทึกรายการแล้ว ✅")

# -----------------------
# Upload PDF/PNG
# -----------------------
st.markdown("### 📂 นำเข้าไฟล์ PDF/PNG")
up = st.file_uploader("เลือกไฟล์", type=["pdf", "png","jpg"]) 

if up is not None:
    if up.type == "application/pdf":
        st.success(f"📄 คุณอัปโหลด PDF: {up.name}") 
        base64_pdf = base64.b64encode(up.read()).decode('utf-8') 
        pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="500" type="application/pdf"></iframe>' 
        st.markdown(pdf_display, unsafe_allow_html=True) 

    elif up.type == "image/png": 
        st.success(f"🖼️ คุณอัปโหลด PNG: {up.name}") 
        st.image(up, caption="ภาพที่อัปโหลด", use_container_width=True) 
    
    elif up.type == "image/jpg": 
        st.success(f"🖼️ คุณอัปโหลด PNG: {up.name}") 
        st.image(up, caption="ภาพที่อัปโหลด", use_container_width=True)

st.markdown("---")

# -----------------------
# Export ข้อมูล
# -----------------------
st.markdown("### 📤 ส่งออกข้อมูล")
csv_buf = StringIO()
st.session_state.data.to_csv(csv_buf, index=False)
st.download_button("ดาวน์โหลด CSV", data=csv_buf.getvalue(), file_name="report.csv", mime="text/csv")

excel_buf = io.BytesIO()
with pd.ExcelWriter(excel_buf, engine="openpyxl") as writer:
    st.session_state.data.to_excel(writer, index=False)
st.download_button("ดาวน์โหลด Excel", data=excel_buf.getvalue(), file_name="report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

pdf_buf = io.BytesIO()
doc = SimpleDocTemplate(pdf_buf, pagesize=A4)
if not st.session_state.data.empty:
    table_data = [st.session_state.data.columns.tolist()] + st.session_state.data.astype(str).values.tolist()
    doc.build([Table(table_data)])
st.download_button("ดาวน์โหลด PDF", data=pdf_buf.getvalue(), file_name="report.pdf", mime="application/pdf")

# -----------------------
# กราฟ (Bar + Pie)
# -----------------------
if not df.empty:
    st.markdown("## 📊 การวิเคราะห์กราฟ")

    # กราฟแท่งรายวัน
    daily = df.groupby(["วันที่","ประเภทรายการ"])["จำนวนเงิน"].sum().reset_index()
    bar_fig = px.bar(daily, x="วันที่", y="จำนวนเงิน", color="ประเภทรายการ", barmode="group", title="รายรับ-รายจ่ายรายวัน")
    st.plotly_chart(bar_fig, use_container_width=True)

    colA, colB = st.columns(2)

    # Pie รายรับ
    with colA:
        income_cat = df[df["ประเภทรายการ"]=="รายรับ"].groupby("หมวดหมู่")["จำนวนเงิน"].sum().reset_index()
        if not income_cat.empty:
            pie_income = px.pie(income_cat, values="จำนวนเงิน", names="หมวดหมู่", title="สัดส่วนรายรับ")
            st.plotly_chart(pie_income, use_container_width=True)

    # Pie รายจ่าย
    with colB:
        expense_cat = df[df["ประเภทรายการ"]=="รายจ่าย"].groupby("หมวดหมู่")["จำนวนเงิน"].sum().reset_index()
        if not expense_cat.empty:
            pie_expense = px.pie(expense_cat, values="จำนวนเงิน", names="หมวดหมู่", title="สัดส่วนรายจ่าย")
            st.plotly_chart(pie_expense, use_container_width=True)


