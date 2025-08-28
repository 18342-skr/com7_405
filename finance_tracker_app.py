"""
Single-file Streamlit Finance Tracker
- Save as: finance_tracker_app.py
- Install requirements:
    pip install streamlit pandas plotly streamlit-lottie python-dateutil xlsxwriter requests
- Run:
    streamlit run finance_tracker_app.py
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
import io

import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_lottie import st_lottie
import requests

# ---------------------------
# Config & Helpers
# ---------------------------
DB_FILE = "finance_app.db"
st.set_page_config(page_title="💸 Finance Tracker", page_icon="💰", layout="wide")

st.markdown("""
<style>
:root{ --bg1: #0f1724; --card: #0b1220; --muted:#9aa3b2; --accent1:#7c3aed; --accent2:#06b6d4; }
.hero{ background: linear-gradient(135deg, rgba(124,58,237,0.15), rgba(6,182,212,0.12)); padding:18px; border-radius:14px;}
.stat-card{ background:var(--card); padding:14px; border-radius:12px; border:1px solid rgba(255,255,255,0.03)}
.small-muted{ color:var(--muted); font-size:13px }
.goal-card{ background: linear-gradient(90deg, rgba(124,58,237,0.06), rgba(6,182,212,0.03)); padding:12px; border-radius:12px }
</style>
""", unsafe_allow_html=True)

# ---------------------------
# Lottie loaders
# ---------------------------
LOTTIE_DASH = "https://lottie.host/ab61f5e9-0bd2-4d1a-8647-1a7b2b2a5b83/AVl9oB7f8e.json"
LOTTIE_ADD = "https://lottie.host/5d4c8b45-fb56-4bc2-a6c5-0b19b0d41c75/5sX8VJQ8Jq.json"
LOTTIE_PIGGY = "https://assets10.lottiefiles.com/packages/lf20_jcikwtux.json"

def load_lottie(url: str):
    try:
        r = requests.get(url, timeout=4)
        if r.status_code == 200:
            return r.json()
    except Exception:
        return None
    return None

# ---------------------------
# Database helpers
# ---------------------------
@contextmanager
def get_conn(path=DB_FILE):
    conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.commit()
        conn.close()

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ttype TEXT CHECK(ttype IN ('income','expense')) NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    note TEXT,
    tdate DATE NOT NULL
);
CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT UNIQUE NOT NULL,
    monthly_limit REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    target_amount REAL NOT NULL,
    created DATE NOT NULL,
    deadline DATE NOT NULL
);
"""

CATEGORY_MAP = {
    "expense": ["อาหาร", "เดินทาง", "ความบันเทิง", "ของใช้ส่วนตัว", "อื่นๆ"],
    "income": ["เงินเดือน", "โบนัส", "ลงทุน", "ของขวัญ", "อื่นๆ"]
}
DEFAULT_CATEGORIES = CATEGORY_MAP["expense"] + CATEGORY_MAP["income"]

def init_db():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.executescript(SCHEMA)
        for c in DEFAULT_CATEGORIES:
            cur.execute("INSERT OR IGNORE INTO budgets (category, monthly_limit) VALUES (?, ?)", (c, 0.0))
init_db()

# ---------------------------
# Query helpers
# ---------------------------
def read_transactions():
    with get_conn() as conn:
        df = pd.read_sql_query("SELECT * FROM transactions ORDER BY tdate DESC, id DESC", conn, parse_dates=["tdate"])
    return df

def add_transaction(ttype, amount, category, note, tdate):
    with get_conn() as conn:
        conn.execute("INSERT INTO transactions (ttype, amount, category, note, tdate) VALUES (?,?,?,?,?)",
                     (ttype, amount, category, note, tdate))

def update_transaction(tid, ttype, amount, category, note, tdate):
    with get_conn() as conn:
        conn.execute("UPDATE transactions SET ttype=?, amount=?, category=?, note=?, tdate=? WHERE id=?",
                     (ttype, amount, category, note, tdate, tid))

def delete_transaction(tid):
    with get_conn() as conn:
        conn.execute("DELETE FROM transactions WHERE id=?", (tid,))

def read_budgets():
    with get_conn() as conn:
        return pd.read_sql_query("SELECT * FROM budgets ORDER BY category", conn)

def set_budget(category, limit_val):
    with get_conn() as conn:
        conn.execute("INSERT INTO budgets (category, monthly_limit) VALUES (?,?) ON CONFLICT(category) DO UPDATE SET monthly_limit=excluded.monthly_limit", (category, float(limit_val)))

def read_goals():
    with get_conn() as conn:
        return pd.read_sql_query("SELECT * FROM goals ORDER BY deadline", conn, parse_dates=["created","deadline"])

def add_goal(name, target_amount, deadline):
    with get_conn() as conn:
        conn.execute("INSERT INTO goals (name, target_amount, created, deadline) VALUES (?,?,?,?)",
                     (name, float(target_amount), date.today(), deadline))

# ---------------------------
# Utility functions
# ---------------------------
def month_period(dt):
    return pd.to_datetime(dt).to_period("M").to_timestamp()

def monthly_summary(df: pd.DataFrame):
    if df.empty:
        return pd.DataFrame(columns=["month","income","expense","balance"])
    g = df.copy()
    g["month"] = g["tdate"].dt.to_period("M").dt.to_timestamp()
    income = g[g["ttype"]=="income"].groupby("month")["amount"].sum()
    expense = g[g["ttype"]=="expense"].groupby("month")["amount"].sum()
    s = pd.concat([income, expense], axis=1).fillna(0.0)
    s.columns = ["income","expense"]
    s["balance"] = s["income"] - s["expense"]
    s = s.reset_index()
    return s.sort_values("month")

def category_breakdown(df: pd.DataFrame, month=None, ttype="expense"):
    if df.empty:
        return pd.DataFrame(columns=["category","amount"])
    g = df.copy()
    if month is not None:
        m0 = pd.to_datetime(month).to_period("M").to_timestamp()
        g = g[g["tdate"].dt.to_period("M").dt.to_timestamp() == m0]
    g = g[g["ttype"]==ttype].groupby("category")["amount"].sum().reset_index()
    g = g.sort_values("amount", ascending=False)
    return g

def current_month_budget_status(df_tx: pd.DataFrame, df_bg: pd.DataFrame):
    start = date.today().replace(day=1)
    end = (pd.to_datetime(start) + pd.offsets.MonthEnd(0)).date()
    this_month = df_tx[(df_tx["ttype"]=="expense") & (df_tx["tdate"]>=pd.to_datetime(start)) & (df_tx["tdate"]<=pd.to_datetime(end))]
    used = this_month.groupby("category")["amount"].sum()
    merged = df_bg.set_index("category").copy()
    merged["used"] = used
    merged["used"].fillna(0.0, inplace=True)
    merged["pct"] = merged.apply(lambda r: (r["used"]/r["monthly_limit"])*100 if r["monthly_limit"]>0 else 0, axis=1)
    merged.reset_index(inplace=True)
    return merged

# ---------------------------
# UI / Navigation
# ---------------------------
with st.sidebar:
    st.header("💸 Finance Tracker")
    page = st.radio("เมนู", ["Dashboard", "Transactions", "Summary", "Budget", "Goals", "Export"], index=0)
    st.markdown("---")
    st.write("Tip: ใช้เมนูด้านบนเพื่อสลับหน้า")

# Load assets
lottie_dash = load_lottie(LOTTIE_DASH)
lottie_add = load_lottie(LOTTIE_ADD)
lottie_pig = load_lottie(LOTTIE_PIGGY)

# Load data
transactions = read_transactions()
budgets = read_budgets()
goals = read_goals()

# ---------------------------
# Dashboard
# ---------------------------
if page == "Dashboard":
    st.markdown('<div class="hero">', unsafe_allow_html=True)
    st.title("🏠 Dashboard — สรุปการเงิน")
    st.markdown('</div>', unsafe_allow_html=True)

    col1, col2 = st.columns([3,1])
    with col1:
        if not transactions.empty:
            total_income = float(transactions[transactions["ttype"]=="income"]["amount"].sum())
            total_expense = float(transactions[transactions["ttype"]=="expense"]["amount"].sum())
            balance = total_income - total_expense

            c1, c2, c3 = st.columns(3)
            c1.markdown('<div class="stat-card">', unsafe_allow_html=True)
            c1.markdown(f"<div style='font-size:20px;font-weight:700;'>฿{total_income:,.2f}</div>", unsafe_allow_html=True)
            c1.markdown("<div class='small-muted'>รายรับทั้งหมด</div>", unsafe_allow_html=True)
            c1.markdown('</div>', unsafe_allow_html=True)

            c2.markdown('<div class="stat-card">', unsafe_allow_html=True)
            c2.markdown(f"<div style='font-size:20px;font-weight:700;'>฿{total_expense:,.2f}</div>", unsafe_allow_html=True)
            c2.markdown("<div class='small-muted'>รายจ่ายทั้งหมด</div>", unsafe_allow_html=True)
            c2.markdown('</div>', unsafe_allow_html=True)

            c3.markdown('<div class="stat-card">', unsafe_allow_html=True)
            colcolor = "#2ecc71" if balance>=0 else "#ff5a5f"
            c3.markdown(f"<div style='font-size:20px;font-weight:700;color:{colcolor}'>฿{balance:,.2f}</div>", unsafe_allow_html=True)
            c3.markdown("<div class='small-muted'>เงินคงเหลือ</div>", unsafe_allow_html=True)
            c3.markdown('</div>', unsafe_allow_html=True)

            # Monthly chart
            ms = monthly_summary(transactions)
            if not ms.empty:
                fig = px.bar(ms, x="month", y=["income","expense"], barmode='group', title="สรุปรายเดือน (รายรับ vs รายจ่าย)")
                st.plotly_chart(fig, use_container_width=True)

            # Category pie for expenses
            cat = category_breakdown(transactions, ttype="expense")
            if not cat.empty and cat['amount'].sum()>0:
                fig2 = px.pie(cat, values='amount', names='category', hole=0.5, title='สัดส่วนรายจ่ายตามหมวด')
                st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("ยังไม่มีข้อมูลธุรกรรม — ไปที่เมนู Transactions เพื่อเพิ่มรายการ")

    with col2:
        if lottie_pig:
            st_lottie(lottie_pig, height=220)
        st.markdown("### เป้าหมายการออม (Quick)")
        gdf = read_goals()
        if not gdf.empty:
            for _, r in gdf.iterrows():
                saved = max(0.0, float(transactions[transactions['ttype']=='income']['amount'].sum()) - float(transactions[transactions['ttype']=='expense']['amount'].sum()))
                pct = min(100, (saved / r['target_amount'])*100) if r['target_amount']>0 else 0
                st.markdown(f"**{r['name']}** — {pct:.0f}%")
                st.progress(pct/100)
                if pct>=100:
                    st.success(f"บรรลุเป้าหมาย: {r['name']} 🎉")
        else:
            st.write("ยังไม่มีเป้าหมาย — ไปที่เมนู Goals เพื่อเพิ่ม")

# ---------------------------
# Transactions
# ---------------------------
elif page == "Transactions":
    st.title("📝 Transactions — เพิ่ม / แก้ไข / ลบ")
    if lottie_add:
        st_lottie(lottie_add, height=160)

    with st.form("add_tx", clear_on_submit=True):
        ttype = st.selectbox("ประเภท", ["expense","income"], index=0)
        amount = st.number_input("จำนวนเงิน (฿)", min_value=0, step=1)
        category = st.selectbox("หมวด", CATEGORY_MAP[ttype])
        note = st.text_input("บันทึก (เช่น ซื้อกาแฟ)")
        tdate = st.date_input("วันที่", value=date.today())
        submitted = st.form_submit_button("➕ เพิ่มรายการ")

    if submitted and amount>0:
        add_transaction(ttype, float(amount), category, note, tdate)
        st.success("บันทึกรายการแล้ว 🎉")
        st.balloons()
        transactions = read_transactions()

    st.markdown("---")
    st.subheader("รายการล่าสุด")
    df = read_transactions()
    if not df.empty:
        st.dataframe(df, use_container_width=True)

        st.markdown("#### แก้ไข / ลบ (ใส่ ID ของรายการ)")
        edit_id = st.number_input("ID", min_value=0)
        if edit_id:
            row = df[df['id']==int(edit_id)]
            if not row.empty:
                r = row.iloc[0]
                with st.form("edit_form"):
                    ttype_e = st.selectbox("ประเภท", ["expense","income"], index=0 if r['ttype']=='expense' else 1)
                    amount_e = st.number_input(
                        "จำนวนเงิน (฿)",
                        value=float(r['amount']),
                        min_value=0.0,
                        step=1.0,
                        format="%.2f"
                    )
                    categories = CATEGORY_MAP[ttype_e]
                    category_e = st.selectbox("หมวด", categories,
                        index=categories.index(r['category']) if r['category'] in categories else 0, key=f"cat_{edit_id}")
                    note_e = st.text_input("บันทึก", value=r['note'] if r['note'] else '')
                    tdate_e = st.date_input("วันที่", value=pd.to_datetime(r['tdate']))

                    # ใช้ปุ่ม submit เดียว + radio เลือกการทำงาน
                    action = st.radio("เลือกการทำงาน", ["บันทึก", "ลบ"], horizontal=True)
                    submitted = st.form_submit_button("ยืนยัน")

                if submitted:
                    if action == "บันทึก":
                        update_transaction(int(edit_id), ttype_e, float(amount_e), category_e, note_e, tdate_e)
                        st.success("แก้ไขเรียบร้อย")
                    elif action == "ลบ":
                        delete_transaction(int(edit_id))
                        st.warning("ลบรายการแล้ว")


  

# ---------------------------
# Summary
# ---------------------------
elif page == "Summary":
    st.title("📊 Summary — วิเคราะห์ข้อมูล")
    df = read_transactions()
    if df.empty:
        st.info("ไม่มีข้อมูลให้สรุป")
    else:
        df['tdate'] = pd.to_datetime(df['tdate'])
        ms = monthly_summary(df)
        st.subheader("แนวโน้มรายเดือน")
        if not ms.empty:
            st.plotly_chart(px.line(ms, x='month', y=['income','expense','balance'], markers=True, title='แนวโน้มรายเดือน'), use_container_width=True)

        st.markdown('---')
        st.subheader('เทียบรายเดือน')
        months = ms['month'].dt.strftime('%Y-%m').tolist()
        if len(months) >= 1:
            a = st.selectbox('เดือน A', months, index=max(0,len(months)-1))
            b = st.selectbox('เดือน B', months, index=max(0,len(months)-2))
            df_a = category_breakdown(df, a, ttype="expense")
            df_b = category_breakdown(df, b, ttype="expense")
            c1, c2 = st.columns(2)
            c1.plotly_chart(
                px.bar(df_a, x='category', y='amount', title=f'รายจ่าย {a}'),use_container_width=True,key=f'bar_a_{a}'
            )
            c2.plotly_chart(
                px.bar(df_b, x='category', y='amount', title=f'รายจ่าย {b}'),use_container_width=True,key=f'bar_b_{b}'
            )


# ---------------------------
# Budget
# ---------------------------
elif page == "Budget":
    st.title("💼 Budget — ตั้งงบประมาณรายเดือน")
    dfb = read_budgets()
    st.dataframe(dfb, use_container_width=True)

    with st.form('set_budget'):
        cat = st.selectbox('หมวดหมู่', DEFAULT_CATEGORIES)
        limit = st.number_input('งบ/เดือน (฿)', min_value=0, step=1)
        ok = st.form_submit_button('💾 ตั้งงบ')
    if ok:
        set_budget(cat, float(limit))
        st.success('บันทึกงบเรียบร้อย')
        budgets = read_budgets()

    st.markdown('---')
    st.subheader('สถานะงบเดือนนี้')
    df_tx = read_transactions()
    status = current_month_budget_status(df_tx, read_budgets())
    if not status.empty:
        for _, r in status.iterrows():
            used = float(r['used'])
            limitv = float(r['monthly_limit'])
            pct = (used/limitv*100) if limitv>0 else 0
            st.markdown(f"**{r['category']}** — ใช้ไป ฿{used:,.0f} / ฿{limitv:,.0f} ({pct:.0f}%)")
            st.progress(min(1.0, pct/100))
            if 80 <= pct < 100:
                st.warning(f"ใกล้เกินงบหมวด {r['category']} ({pct:.0f}%)")
            if pct >= 100:
                st.error(f"เกินงบหมวด {r['category']} ({pct:.0f}%)")

# ---------------------------
# Goals
# ---------------------------
elif page == "Goals":
    st.title("🎯 Goals — ตั้งเป้าหมายการออม / ลงทุน")
    gdf = read_goals()
    st.dataframe(gdf, use_container_width=True)

    with st.form('goal_form'):
        name = st.text_input('ชื่อเป้าหมาย (เช่น ซื้อ iPad)')
        target = st.number_input('จำนวนเป้าหมาย (฿)', min_value=0, step=1)
        deadline = st.date_input('วันที่ต้องการให้สำเร็จ', min_value=date.today())
        submit = st.form_submit_button('➕ เพิ่มเป้าหมาย')
    if submit and target>0 and name.strip():
        add_goal(name, float(target), deadline)
        st.success('เพิ่มเป้าหมายเรียบร้อย')
        goals = read_goals()

# ---------------------------
# Export
# ---------------------------
elif page == "Export":
    st.title("📤 Export Data")
    df = read_transactions()
    if df.empty:
        st.info("ไม่มีข้อมูลให้ Export")
    else:
        # 🔹 แปลงคอลัมน์วันที่ให้อยู่ในรูปแบบอ่านง่าย
        df = df.copy()
        df["tdate"] = pd.to_datetime(df["tdate"]).dt.strftime("%Y-%m-%d")
        
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, index=False, sheet_name='Transactions')
        
        st.download_button(
            "📥 ดาวน์โหลด Excel", 
            output.getvalue(), 
            "transactions.xlsx"
        )

