# ------------------------------------------------------------
# 💬 Chat + Cost Estimator (OpenAI Responses API, 1-page)
# - モデルを選んでチャット → 各ターンの概算コストを円で表示
# - 履歴送信は「履歴なし」「直近 N ターン」の二様（ラジオで選択）
# - usage(dict) / usage(dataclass) の両対応（再描画時エラー対策）
# - secrets.toml / 環境変数の両方から API Key を取得（フォールバック）
# ------------------------------------------------------------
from __future__ import annotations
import os
from dataclasses import dataclass
import streamlit as st
from openai import OpenAI

# ====== ページ設定 ======
st.set_page_config(page_title="Chat + 概算料金", page_icon="💬", layout="centered")
st.title("💬 Chat + 概算料金（モデル比較）")

# ====== 価格テーブル（USD / 1,000,000 tokens） ======
PRICING_USD_PER_MTOKENS = {
    "gpt-5":        {"in": 1.25,  "out": 10.00},
    "gpt-5-mini":   {"in": 0.25,  "out": 2.00},
    "gpt-5-nano":   {"in": 0.05,  "out": 0.40},
    "gpt-4o":       {"in": 5.00,  "out": 15.00},
    "gpt-4o-mini":  {"in": 0.60,  "out": 2.40},
    "o3":           {"in": 2.00,  "out": 8.00},
    "o1":           {"in": 15.00, "out": 60.00},
    "o1-pro":       {"in": 150.0, "out": 600.0},
}
MODEL_OPTIONS = list(PRICING_USD_PER_MTOKENS.keys())

# ====== 為替（USD→JPY）と履歴送信モード ======
DEFAULT_USDJPY = 150.0
with st.sidebar:
    model = st.selectbox("モデル", MODEL_OPTIONS, index=MODEL_OPTIONS.index("gpt-4o-mini") if "gpt-4o-mini" in MODEL_OPTIONS else 0)
    st.caption("モデルごとに速度/品質/料金が変わります。")

    usd_jpy = st.number_input("為替レート（USD→JPY）", min_value=50.0, max_value=400.0, value=DEFAULT_USDJPY, step=0.5)

    history_mode = st.radio(
        "履歴送信モード",
        options=["履歴なし", "直近 N ターン"],
        index=1,
        help="※ 履歴を送るほど input tokens が増えて料金も上がります"
    )
    history_turns = st.number_input(
        "N（片側：user+assistant を1ターンと数える）",
        min_value=1, max_value=50, value=6, step=1, disabled=(history_mode == "履歴なし")
    )

    if st.button("履歴クリア", use_container_width=True):
        st.session_state.clear()
        st.rerun()

# ====== API Key 取得（secrets -> 環境変数 -> 一時入力） ======
def get_api_key() -> str | None:
    key = None
    try:
        if hasattr(st, "secrets"):
            key = st.secrets.get("openai", {}).get("api_key")
    except Exception:
        key = None
    if not key:
        key = os.getenv("OPENAI_API_KEY")
    return key

api_key = get_api_key()
if not api_key:
    with st.sidebar:
        tmp = st.text_input("OpenAI API Key（一時入力・保存されません）", type="password")
        if tmp:
            api_key = tmp
    if not api_key:
        st.error("OpenAI API キーが見つかりません。`.streamlit/secrets.toml` の `[openai].api_key` または環境変数 `OPENAI_API_KEY` を設定してください。")
        st.stop()

client = OpenAI(api_key=api_key)

# ====== コスト計算 ======
@dataclass
class TurnUsage:
    prompt_tokens: int
    completion_tokens: int
    input_cost_usd: float
    output_cost_usd: float
    total_cost_jpy: float

def estimate_cost(model: str, in_tokens: int, out_tokens: int, usd_jpy: float) -> TurnUsage:
    p = PRICING_USD_PER_MTOKENS.get(model)
    if not p:
        return TurnUsage(in_tokens, out_tokens, 0.0, 0.0, 0.0)
    in_usd  = (in_tokens  / 1_000_000) * p["in"]
    out_usd = (out_tokens / 1_000_000) * p["out"]
    total_jpy = (in_usd + out_usd) * usd_jpy
    return TurnUsage(in_tokens, out_tokens, in_usd, out_usd, total_jpy)

def _norm_usage(u):
    """dict でも dataclass でも OK にして必要な値を取り出す"""
    def _get(obj, attr, default=0):
        if isinstance(obj, dict):
            return obj.get(attr, default)
        return getattr(obj, attr, default)
    prompt_tokens     = _get(u, "prompt_tokens", _get(u, "input_tokens", 0))
    completion_tokens = _get(u, "completion_tokens", _get(u, "output_tokens", 0))
    input_cost_usd    = float(_get(u, "input_cost_usd", 0.0))
    output_cost_usd   = float(_get(u, "output_cost_usd", 0.0))
    total_cost_jpy    = float(_get(u, "total_cost_jpy", 0.0))
    return prompt_tokens, completion_tokens, input_cost_usd, output_cost_usd, total_cost_jpy

# ====== セッション初期化 ======
if "messages" not in st.session_state:
    st.session_state.messages = []  # [{role, content, usage?}]
if "total_cost_jpy" not in st.session_state:
    st.session_state.total_cost_jpy = 0.0

# ====== 履歴描画 ======
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if "usage" in m and m["usage"] is not None:
            pt, ct, inusd, ousd, jpy = _norm_usage(m["usage"])
            st.caption(
                f"🧮 tokens: in {pt}, out {ct} | "
                f"cost: ${inusd:.6f} + ${ousd:.6f} → **¥{jpy:.4f}**"
            )

st.caption(f"💰 会話合計（概算）: **¥{st.session_state.total_cost_jpy:.4f}**")

# ====== 入力欄 ======
user_text = st.chat_input("メッセージを入力…")

if user_text:
    # ユーザー発言
    st.session_state.messages.append({"role": "user", "content": user_text})
    with st.chat_message("user"):
        st.markdown(user_text)

    # ---- 送信する履歴を構築（二様） ----
    conv = []
    if history_mode == "直近 N ターン":
        # user/assistant だけを抽出
        ua_only = [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.messages
            if m["role"] in ("user", "assistant")
        ]
        # 直近 N ターン分（user+assistant=2発話を1ターンと数える）→末尾から 2*N 発話
        conv = ua_only[-2 * int(history_turns):]

    # 今回の発話を末尾に追加（履歴なしモードでも必ず追加）
    conv.append({"role": "user", "content": user_text})

    try:
        # Responses API 呼び出し
        response = client.responses.create(
            model=model,
            input=conv,
        )

        # 出力テキスト
        assistant_text = response.output_text

        # 使用トークン（Responses API は input_tokens / output_tokens）
        in_tok  = int(getattr(response.usage, "input_tokens", 0) or 0)
        out_tok = int(getattr(response.usage, "output_tokens", 0) or 0)

        # 概算コスト
        usage_est = estimate_cost(model, in_tok, out_tok, usd_jpy)

        # 表示
        with st.chat_message("assistant"):
            st.markdown(assistant_text)
            st.caption(
                f"🧮 tokens: in {usage_est.prompt_tokens}, out {usage_est.completion_tokens} | "
                f"cost: ${usage_est.input_cost_usd:.6f} + ${usage_est.output_cost_usd:.6f} → **¥{usage_est.total_cost_jpy:.4f}**"
            )

        # 保存（dict で保存）
        st.session_state.messages.append({
            "role": "assistant",
            "content": assistant_text,
            "usage": usage_est.__dict__,
        })
        st.session_state.total_cost_jpy += usage_est.total_cost_jpy

    except Exception as e:
        st.error(f"API 呼び出しでエラー: {e}")
