# app.py
# ------------------------------------------------------------
# 🏠 Home (Streamlit)
# - 「チャット＋概算料金」ページへのリンク
# - 主要モデルの概算単価表（円換算）を表示
# ------------------------------------------------------------
from __future__ import annotations
import streamlit as st
import pandas as pd

st.set_page_config(page_title="Home", page_icon="🏠", layout="centered")
st.title("🏠 試験用チャット（モデル別コスト見積り）")

st.write(
    "このデモは **OpenAI GPT API** を使ってチャットしつつ、"
    "**各ターンの概算料金** を表示するサンプルです。"
)

# ====== 為替設定 ======
DEFAULT_USDJPY = 150.0
with st.sidebar:
    usd_jpy = st.number_input(
        "為替レート（USD→JPY）", value=DEFAULT_USDJPY, step=0.5, min_value=50.0, max_value=400.0
    )
    st.caption("円換算の目安として使用します。")

# ====== 価格表（1,000,000 tokens あたりの USD） ======
PRICING_USD_PER_MTOKENS = {
    "gpt-5":        {"input": 1.25,  "output": 10.00},
    "gpt-5-mini":   {"input": 0.25,  "output": 2.00},
    "gpt-5-nano":   {"input": 0.05,  "output": 0.40},
    "gpt-4o":       {"input": 5.00,  "output": 15.00},
    "gpt-4o-mini":  {"input": 0.60,  "output": 2.40},
    "o3":           {"input": 2.00,  "output": 8.00},
    "o1":           {"input": 15.00, "output": 60.00},
    "o1-pro":       {"input": 150.0, "output": 600.0},
}

# ====== 円換算の表を作成 ======
rows = []
for model, p in PRICING_USD_PER_MTOKENS.items():
    rows.append({
        "モデル": model,
        "入力 単価（USD/Mtok）": p["input"],
        "出力 単価（USD/Mtok）": p["output"],
        "入力 目安（円/Mtok）": round(p["input"] * usd_jpy, 2),
        "出力 目安（円/Mtok）": round(p["output"] * usd_jpy, 2),
    })

df = pd.DataFrame(rows).sort_values("モデル")
st.subheader("主要モデルの単価（概算・円換算）")
st.dataframe(df, hide_index=True, use_container_width=True)
st.caption("※ 実料金は OpenAI の最新 Pricing に従います。ここは目安です。")

st.divider()

# ====== ページリンク ======
st.subheader("使ってみる")
st.write("👇 下のリンクから、チャット＋概算料金ページへ移動します。")
st.page_link("pages/01_GPTモデル比較.py", label="💬 Chat + 概算料金（モデル比較）", icon="💬")

with st.expander("ℹ️ 使い方 / 構成メモ", expanded=False):
    st.markdown(
        """
        - `pages/01_GPTモデル比較.py` が実際のチャット＆料金見積りページです  
        - 価格は 1,000,000 tokens（= 100万トークン）単位の USD をベースに、為替で円換算しています  
        - **注意**: 料金・モデルは変動します。公式 Pricing を定期的に確認して辞書を書き換えてください  
        - 秘密鍵は `.streamlit/secrets.toml`（ `[openai].api_key` ）に置いてください
        """
    )
