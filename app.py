import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from datetime import datetime

# --- 1. 資料庫初始化 ---
def init_db():
    conn = sqlite3.connect('accounting_firm_final.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS work_logs 
                 (id INTEGER PRIMARY KEY, user TEXT, customer TEXT, category TEXT, hours REAL, date TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS contracts 
                 (customer TEXT, category TEXT, price REAL, PRIMARY KEY (customer, category))''')
    c.execute('''CREATE TABLE IF NOT EXISTS customers (name TEXT PRIMARY KEY, status TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS categories (name TEXT PRIMARY KEY)''')
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT)''')
    c.execute("INSERT OR IGNORE INTO users VALUES ('admin', 'admin123', 'Admin')")
    conn.commit()
    conn.close()

init_db()
db_name = 'accounting_firm_final.db'

# --- 2. 登入邏輯 ---
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False

if not st.session_state.logged_in:
    st.title("⚖️ 事務所管理系統")
    with st.form("login_form"):
        u = st.text_input("帳號")
        p = st.text_input("密碼", type="password")
        if st.form_submit_button("登入"):
            conn = sqlite3.connect(db_name)
            user_data = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (u, p)).fetchone()
            conn.close()
            if user_data:
                st.session_state.logged_in, st.session_state.user, st.session_state.role = True, user_data[0], user_data[2]
                st.rerun()
            else: st.error("帳號或密碼錯誤")
    st.stop()

# --- 3. 側邊欄導覽設計 ---
st.sidebar.title(f"👤 {st.session_state.user}")
st.sidebar.write(f"權限：{st.session_state.role}")

# 根據權限顯示不同的選單
if st.session_state.role == "Admin":
    menu = st.sidebar.radio(
        "功能導覽",
        ["📈 獲利分析", "💰 報價設定", "🏢 客戶管理", "📂 類別設定", "👤 員工管理"]
    )
else:
    menu = st.sidebar.radio("功能導覽", ["📝 報工頁面"])

if st.sidebar.button("登出系統"):
    st.session_state.clear()
    st.rerun()

# --- 4. 二次確認刪除彈出視窗 ---
@st.dialog("確定要刪除嗎？")
def confirm_delete_dialog(item_type, item_id):
    st.warning(f"確定要刪除該 {item_type}：**{item_id}** 嗎？")
    if st.button("確定刪除", type="primary"):
        conn = sqlite3.connect(db_name)
        if item_type == "客戶":
            conn.execute("DELETE FROM customers WHERE name=?", (item_id,))
            conn.execute("DELETE FROM contracts WHERE customer=?", (item_id,))
        elif item_type == "類別":
            conn.execute("DELETE FROM categories WHERE name=?", (item_id,))
        elif item_type == "員工":
            conn.execute("DELETE FROM users WHERE username=?", (item_id,))
        elif item_type == "報價":
            cus, cat = item_id.split(" | ")
            conn.execute("DELETE FROM contracts WHERE customer=? AND category=?", (cus, cat))
        conn.commit()
        conn.close()
        st.rerun()

# --- 5. 主畫面內容分流 ---
conn = sqlite3.connect(db_name)

if menu == "📈 獲利分析":
    st.header("營運數據分析")
    df_logs = pd.read_sql_query("SELECT * FROM work_logs", conn)
    df_contracts = pd.read_sql_query("SELECT * FROM contracts", conn)
    if not df_contracts.empty:
        log_summary = df_logs.groupby(['customer', 'category'])['hours'].sum().reset_index()
        summary = pd.merge(df_contracts, log_summary, on=['customer', 'category'], how='left').fillna(0)
        st.dataframe(summary, use_container_width=True)
        fig = px.bar(summary, x='customer', y='hours', color='category', barmode='group', title="各客戶投入工時統計")
        st.plotly_chart(fig, use_container_width=True)
    else: st.info("尚未設定報價資料")

elif menu == "💰 報價設定":
    st.header("合約報價設定")
    custs = pd.read_sql_query("SELECT name FROM customers WHERE status='進行中'", conn)['name'].tolist()
    cats = pd.read_sql_query("SELECT name FROM categories", conn)['name'].tolist()
    with st.form("set_p"):
        c1, c2, c3 = st.columns(3)
        s_cus = c1.selectbox("客戶", custs if custs else ["無項目"])
        s_cat = c2.selectbox("類別", cats if cats else ["無項目"])
        val = c3.number_input("合約價", min_value=0)
        if st.form_submit_button("儲存報價") and s_cus != "無項目":
            conn.execute("INSERT OR REPLACE INTO contracts VALUES (?, ?, ?)", (s_cus, s_cat, val))
            conn.commit(); st.rerun()
    
    st.subheader("目前報價單")
    df_p = pd.read_sql_query("SELECT * FROM contracts", conn)
    for r in df_p.itertuples():
        col1, col2 = st.columns([4, 1])
        col1.write(f"💰 {r.customer} - {r.category}: ${r.price}")
        if col2.button("🗑️", key=f"dp_{r.Index}"):
            confirm_delete_dialog("報價", f"{r.customer} | {r.category}")

elif menu == "🏢 客戶管理":
    st.header("客戶狀態管理")
    with st.form("add_c"):
        nc = st.text_input("新增客戶名稱")
        if st.form_submit_button("新增"):
            conn.execute("INSERT OR IGNORE INTO customers VALUES (?, '進行中')", (nc,))
            conn.commit(); st.rerun()
    
    df_c = pd.read_sql_query("SELECT * FROM customers", conn)
    for r in df_c.itertuples():
        col1, col2, col3 = st.columns([2, 1, 1])
        col1.write(f"🏢 {r.name}")
        new_s = col2.selectbox("狀態", ["進行中", "已結案", "已轉出"], index=["進行中", "已結案", "已轉出"].index(r.status), key=f"s_{r.name}")
        if new_s != r.status:
            conn.execute("UPDATE customers SET status=? WHERE name=?", (new_s, r.name))
            conn.commit(); st.rerun()
        if col3.button("🗑️ 刪除", key=f"dc_{r.name}"):
            confirm_delete_dialog("客戶", r.name)

elif menu == "📂 類別設定":
    st.header("業務類別管理")
    with st.form("add_cat"):
        nct = st.text_input("新類別 (如: 記帳)")
        if st.form_submit_button("新增類別"):
            conn.execute("INSERT OR IGNORE INTO categories VALUES (?)", (nct,))
            conn.commit(); st.rerun()
    
    df_cat = pd.read_sql_query("SELECT * FROM categories", conn)
    for r in df_cat.itertuples():
        c1, c2 = st.columns([4, 1])
        c1.write(f"📂 {r.name}")
        if c2.button("🗑️", key=f"dcat_{r.name}"):
            confirm_delete_dialog("類別", r.name)

elif menu == "👤 員工管理":
    st.header("員工帳號管理")
    with st.form("add_u"):
        nu, np = st.text_input("帳號"), st.text_input("密碼", "123")
        if st.form_submit_button("建立員工"):
            conn.execute("INSERT OR IGNORE INTO users VALUES (?, ?, 'Employee')", (nu, np))
            conn.commit(); st.rerun()
    
    df_u = pd.read_sql_query("SELECT username FROM users WHERE role='Employee'", conn)
    for r in df_u.itertuples():
        c1, c2 = st.columns([4, 1])
        c1.write(f"👤 {r.username}")
        if c2.button("🗑️", key=f"du_{r.username}"):
            confirm_delete_dialog("員工", r.username)

elif menu == "📝 報工頁面":
    st.title("📝 報工系統")
    active_c = pd.read_sql_query("SELECT co.customer, co.category FROM contracts co JOIN customers cu ON co.customer = cu.name WHERE cu.status = '進行中'", conn)
    if active_c.empty: st.warning("目前無有效合約項目")
    else:
        with st.form("log"):
            opts = active_c.apply(lambda x: f"{x['customer']} - {x['category']}", axis=1).tolist()
            choice = st.selectbox("工作項目", opts)
            cus, cat = choice.split(" - ")
            hr = st.number_input("時數", 0.5, step=0.5)
            dt = st.date_input("日期")
            if st.form_submit_button("提交"):
                conn.execute("INSERT INTO work_logs (user, customer, category, hours, date) VALUES (?, ?, ?, ?, ?)", (st.session_state.user, cus, cat, hr, str(dt)))
                conn.commit(); st.success("已記錄")

conn.close()