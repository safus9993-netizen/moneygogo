import streamlit as st
import pandas as pd
import requests

st.set_page_config(page_title="公股銀行外幣匯率比較與換算", layout="wide", page_icon="🏦")

st.title("🏦 銀行外幣匯率比較與即時換算")
st.markdown("自動抓取各家銀行匯率，幫您找出換最划算的銀行，並附帶試算計算機！")

# --- 1. 幣值切換 ---
CURRENCIES = {
    "日圓 (JPY)": "JPY",
    "美金 (USD)": "USD",
    "歐元 (EUR)": "EUR",
    "英鎊 (GBP)": "GBP",
    "澳幣 (AUD)": "AUD",
    "加幣 (CAD)": "CAD",
    "韓元 (KRW)": "KRW",
    "人民幣 (CNY)": "CNY",
    "港幣 (HKD)": "HKD"
}

# 八大公股銀行關鍵字
PUBLIC_BANKS = [
    "臺灣", "台灣", # 包含臺銀、台銀、台灣企銀
    "土地",
    "合作金庫", 
    "第一", 
    "華南", 
    "彰化", 
    "兆豐",
    "企銀"
]

st.markdown("### 1️⃣ 篩選條件與外幣")
col_opts1, col_opts2 = st.columns([1, 2])
with col_opts1:
    selected_name = st.selectbox("請選擇外幣種類：", list(CURRENCIES.keys()), label_visibility="collapsed")
    currency_code = CURRENCIES[selected_name]

with col_opts2:
    st.write("") # 讓 Checkbox 排版對齊用
    only_public = st.checkbox("🏛️ 僅顯示「八大公股銀行」 (剔除民營)", value=True, help="只顯示臺灣銀行、土地銀行、合作金庫、第一、華南、彰化、兆豐與臺灣企銀")

@st.cache_data(ttl=600)  # 快取 10 分鐘
def fetch_bank_rates(currency):
    url = f"https://www.findrate.tw/{currency}/"
    headers = {
         'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    try:
        res = requests.get(url, headers=headers, timeout=10)
        res.raise_for_status()
        
        dfs = pd.read_html(res.text)
        
        df = None
        for temp_df in dfs:
            if "臺灣銀行" in temp_df.to_string() or "台灣銀行" in temp_df.to_string():
                df = temp_df
                break
                
        if df is None:
            return pd.DataFrame()
            
        if len(df.columns) >= 6:
            df = df.iloc[:, :6]
            df.columns = ["銀行名稱", "現鈔買入", "現鈔賣出", "即期買入", "即期賣出", "更新時間"]
        else:
            return pd.DataFrame()
            
        df = df.dropna(subset=['銀行名稱', '現鈔賣出'])
        
        for col in ["現鈔買入", "現鈔賣出", "即期買入", "即期賣出"]:
            df[col] = pd.to_numeric(df[col].astype(str).str.replace(r'[^\d.]', '', regex=True), errors='coerce').fillna(999999)
        
        df_valid = df[df["現鈔賣出"] < 999990].copy()
        
        return df_valid
    except Exception as e:
        return pd.DataFrame()

with st.spinner(f"正在抓取銀行 {currency_code} 最新匯率..."):
    df = fetch_bank_rates(currency_code)

if not df.empty:
    
    # 進行公股銀行過濾
    if only_public:
        df = df[df["銀行名稱"].apply(lambda name: any(pb in name for pb in PUBLIC_BANKS))]
        
    if df.empty:
         st.warning("您選擇的條件下目前沒有可用的銀行匯率。")
         st.stop()
         
    # 取現鈔賣出最低的那個 bank
    best_idx = df['現鈔賣出'].idxmin()
    best_cash_bank = df.loc[best_idx]
    
    st.markdown("---")
    st.markdown("### 2️⃣ 最佳推薦與試算機 (可自選銀行)")
    
    col_result, col_calc = st.columns([1, 1], gap="large")
    
    available_banks = df['銀行名稱'].tolist()
    
    with col_result:
        st.success(f"### 🎉 系統判定最划算：**{best_cash_bank['銀行名稱']}**")
        st.markdown(f"**最低現鈔賣出匯率：** `{best_cash_bank['現鈔賣出']}` (無手續費等考量情況下最優)")
        
        st.write("---")
        calc_mode = st.radio("試算基準選擇：", ["✨ 使用系統推薦的最划算銀行", "🏦 自行指定公司附近的銀行"])
        
        if calc_mode == "🏦 自行指定公司附近的銀行":
            chosen_bank_name = st.selectbox("請選擇您想要的銀行：", available_banks)
            # 找到選定銀行的那筆資料
            selected_bank_row = df[df['銀行名稱'] == chosen_bank_name].iloc[0]
            st.info(f"👉 您已選擇使用 **{selected_bank_row['銀行名稱']}** 的匯率。其現鈔賣出為：`{selected_bank_row['現鈔賣出']}` (更新時間: {selected_bank_row['更新時間']})")
        else:
            selected_bank_row = best_cash_bank

    with col_calc:
        # 換算工具
        calc_rate = selected_bank_row['現鈔賣出']
        st.info(f"🧮 **快速換算機** (套用 **{selected_bank_row['銀行名稱']}** 匯率)")
        
        twd_input = st.number_input("💵 **我有台幣 (TWD) 預算：**", min_value=0.0, value=10000.0, step=1000.0)
        
        if calc_rate > 0 and calc_rate < 999990:
            foreign_amount = twd_input / calc_rate
            st.markdown(f"<h4 style='color: #2e66ff;'>👉 大約可換到： <strong>{foreign_amount:,.2f} {currency_code}</strong></h4><br>", unsafe_allow_html=True)
            
            # 或者是反向算出需要多少台幣
            foreign_target = st.number_input(f"💴 **或是我指定想要兌換的 {currency_code} 數量：**", min_value=0.0, value=foreign_amount, step=1000.0)
            twd_needed = foreign_target * calc_rate
            st.markdown(f"<h4 style='color: #ef4444;'>👉 大約需準備： <strong>{twd_needed:,.0f} TWD</strong></h4>", unsafe_allow_html=True)
        else:
            st.error(f"⚠️ **{selected_bank_row['銀行名稱']}** 目前可能沒有提供 {currency_code} 現鈔賣出服務或匯率無資料。")

    
    st.markdown("---")
    st.subheader(f"🏦 銀行 {currency_code} 匯率排行榜")
    
    display_df = df.copy()
    display_df = display_df.sort_values(by="現鈔賣出", ascending=True).reset_index(drop=True)
    
    for col in ["現鈔買入", "現鈔賣出", "即期買入", "即期賣出"]:
        display_df[col] = display_df[col].apply(lambda x: f"{x:.4f}" if x < 999990 else "--")
        
    st.dataframe(
        display_df,
        column_config={
            "銀行名稱": st.column_config.TextColumn("🏦 銀行名稱", width="medium"),
            "現鈔買入": st.column_config.TextColumn("現鈔買入"),
            "現鈔賣出": st.column_config.TextColumn("現鈔賣出 ✨(越低越好)", help="銀行賣給你外幣現鈔的價格"),
            "即期買入": st.column_config.TextColumn("即期買入"),
            "即期賣出": st.column_config.TextColumn("即期賣出"),
            "更新時間": st.column_config.TextColumn("🕒 更新時間"),
        },
        use_container_width=True,
        hide_index=True
    )
    
else:
    st.warning(f"目前可能遭遇到網站阻擋或是 {currency_code} 暫無資料，請稍後再試。")
