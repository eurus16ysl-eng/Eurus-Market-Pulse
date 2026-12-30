"""Eurus Finance Lab — public educational demo. No private credentials."""
import json
from urllib.parse import urlencode
from urllib.request import urlopen

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Eurus Finance Lab", page_icon="📈", layout="wide")
st.title("Eurus Finance Lab")
st.caption("金融与宏观经济数据实验室 · Finance & Macroeconomics")

SYMBOLS = {"科技组合示例 / Tech": (7, 0.0007, 0.017), "消费组合示例 / Consumer": (22, 0.0004, 0.012), "宽基组合示例 / Broad market": (41, 0.0003, 0.009)}
COUNTRIES = {"中国 China": "CHN", "美国 United States": "USA", "加拿大 Canada": "CAN", "印度 India": "IND"}
INDICATORS = {"实际 GDP 增长率 (%)": ("NY.GDP.MKTP.KD.ZG", "%"), "人均 GDP (current USD)": ("NY.GDP.PCAP.CD", "USD"), "预期寿命 (years)": ("SP.DYN.LE00.IN", "years")}

@st.cache_data
def simulated_prices(name):
    seed, drift, sigma = SYMBOLS[name]
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2023-01-02", periods=750)
    returns = rng.normal(drift, sigma, len(dates))
    close = 100 * np.exp(np.cumsum(returns))
    open_ = np.r_[100, close[:-1]] * np.exp(rng.normal(0, sigma / 4, len(dates)))
    high = np.maximum(open_, close) * (1 + rng.uniform(0.001, 0.012, len(dates)))
    low = np.minimum(open_, close) * (1 - rng.uniform(0.001, 0.012, len(dates)))
    volume = rng.integers(90000, 900000, len(dates))
    return pd.DataFrame({"Date": dates, "Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume})

def analytics(data):
    prices = data["Close"]
    ret = prices.pct_change().dropna()
    cumulative = prices.iloc[-1] / prices.iloc[0] - 1
    volatility = ret.std() * np.sqrt(252) if len(ret) > 1 else np.nan
    drawdown = prices / prices.cummax() - 1
    return cumulative, volatility, drawdown.min(), drawdown

@st.cache_data(ttl=86400, max_entries=40, show_spinner=False)
def get_wdi(codes, indicator, start, end):
    url = f"https://api.worldbank.org/v2/country/{';'.join(codes)}/indicator/{indicator}?" + urlencode({"format":"json", "date":f"{start}:{end}", "per_page":500, "source":2})
    with urlopen(url, timeout=15) as response:
        payload = json.load(response)
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        return pd.DataFrame(columns=["Country", "Year", "Value"])
    rows = [{"Country": r["country"]["value"], "Year": int(r["date"]), "Value": r["value"]} for r in payload[1] if r.get("value") is not None]
    return pd.DataFrame(rows, columns=["Country", "Year", "Value"]).sort_values(["Country", "Year"])

@st.cache_data(ttl=86400, max_entries=10, show_spinner=False)
def get_source(indicator):
    url = f"https://api.worldbank.org/v2/indicator/{indicator}?format=json&source=2"
    with urlopen(url, timeout=15) as response:
        p = json.load(response)
    return p[1][0].get("sourceOrganization", "World Development Indicators") if isinstance(p, list) and len(p) > 1 and p[1] else "World Development Indicators"

with st.sidebar:
    st.header("Data Lab")
    page = st.radio("模块 / Module", ["全球市场行情 / Market Monitor", "股票与风险分析 (模拟)", "宏观经济数据 (真实)", "项目与数据说明"])
    st.divider()
    st.caption("Public edition · Educational portfolio project")

if page == "全球市场行情 / Market Monitor":
    st.subheader("全球市场行情 / Global Market Monitor")
    st.caption("行情由 TradingView 官方组件直接提供；交易所、经纪商报价及市场时段会影响数据延迟。并非所有标的均支持网站展示。")
    st.markdown("**选择分类以观察市场：** 全球指数参考报价、中国及香港、ETF、外汇、风险与商品、美股、数字资产。点击标的查看行情图表。")
    components.html("""<style>html,body{margin:0;padding:0;width:100%;height:100%;} tv-market-overview{display:block;width:100%;height:590px;}</style>
<script type="module" src="https://widgets.tradingview-widget.com/w/en/tv-market-overview.js"></script>
<tv-market-overview symbol-sectors='[{"sectionName":"US & global","symbols":["FOREXCOM:SPXUSD","FOREXCOM:NSXUSD","FOREXCOM:DJI","FOREXCOM:UKXGBP"]},{"sectionName":"China & HK","symbols":["SSE:000300","INDEX:HSI","SSE:513100"]},{"sectionName":"ETF","symbols":["NASDAQ:QQQ","AMEX:SPY","SSE:513100"]},{"sectionName":"FX","symbols":["TVC:DXY","OANDA:USDCNH","OANDA:EURUSD","OANDA:USDJPY"]},{"sectionName":"Risk & commodities","symbols":["TVC:VIX","OANDA:XAUUSD","TVC:USOIL","TVC:SILVER"]},{"sectionName":"US stocks","symbols":["NASDAQ:AAPL","NASDAQ:NVDA","NASDAQ:TSLA","NASDAQ:ADBE"]},{"sectionName":"Crypto","symbols":["BITSTAMP:BTCUSD","BITSTAMP:ETHUSD","CRYPTO:XRPUSD"]}]'></tv-market-overview>""", height=620, scrolling=True)
    st.caption("FOREXCOM 的指数报价、TVC 商品及部分风险指标属于参考报价或 CFD；并非交易所官方指数或期货结算价。USD/CNH 是离岸人民币。行情展示不作为交易或下单依据。")
    st.markdown("[TradingView 官方行情](https://www.tradingview.com/markets/) · [组件可用市场及数据授权](https://www.tradingview.com/widget-docs/markets/) · [数据延迟说明](https://www.tradingview.com/widget-docs/faq/data/)")
    st.caption("组件由访问者浏览器直接加载；若未显示行情，请检查网络或使用上述官方链接。本站不下载或转售组件数据。")
elif page == "股票与风险分析 (模拟)":
    st.subheader("股票走势与风险 / Market Analytics")
    st.warning("教学模拟数据：所有价格、成交量与组合名称均为程序生成，并非真实股票行情。")
    a,b = st.columns([2,1])
    names = a.multiselect("选择模拟组合", list(SYMBOLS), default=list(SYMBOLS)[:2])
    length = b.selectbox("观测窗口（交易日）", [60, 120, 250, 500, 750], index=2)
    if not names:
        st.info("至少选择一个模拟组合。")
        st.stop()
    selected = {name: simulated_prices(name).tail(length).copy() for name in names}
    primary = selected[names[0]]
    cumul, vol, mdd, dd = analytics(primary)
    x,y,z,w = st.columns(4)
    x.metric("最后收盘价 (模拟)", f"{primary.Close.iloc[-1]:.2f}")
    y.metric("累计价格变化", f"{cumul:.1%}")
    z.metric("年化波动率", f"{vol:.1%}")
    w.metric("最大回撤", f"{mdd:.1%}")
    st.caption(f"指标针对首个选定组合。年化波动率假设每年252个交易日；模拟价格变化未计交易费用。")
    st.markdown("#### K线图与均线 / Candlestick & SMA")
    primary["SMA20"] = primary.Close.rolling(20).mean()
    primary["Rising"] = np.where(primary.Close >= primary.Open, "上涨", "下跌")
    base = alt.Chart(primary).encode(x=alt.X("Date:T", title="交易日"), color=alt.Color("Rising:N", scale=alt.Scale(domain=["上涨", "下跌"], range=["#d15b56", "#369381"]), title="方向"))
    wick = base.mark_rule().encode(y=alt.Y("Low:Q", scale=alt.Scale(zero=False), title="模拟价格"), y2="High:Q")
    candle = base.mark_bar(size=4).encode(y=alt.Y("Open:Q", scale=alt.Scale(zero=False)), y2="Close:Q", tooltip=["Date:T", "Open:Q", "High:Q", "Low:Q", "Close:Q"])
    ma = alt.Chart(primary).mark_line(color="#557cc5").encode(x="Date:T", y="SMA20:Q")
    st.altair_chart((wick+candle+ma).properties(height=330), use_container_width=True)
    st.markdown("#### 成交量 / Volume")
    st.altair_chart(base.mark_bar().encode(y=alt.Y("Volume:Q", title="模拟成交量")).properties(height=140), use_container_width=True)
    st.markdown("#### 同一起点的组合比较 / Indexed Performance")
    compare = pd.DataFrame({n: d.set_index("Date").Close / d.Close.iloc[0] * 100 for n,d in selected.items()})
    st.line_chart(compare)
    st.markdown("#### 回撤 / Drawdown")
    st.area_chart(pd.DataFrame({"Drawdown %": dd.to_numpy()*100}, index=primary.Date))
    st.dataframe(primary[["Date","Open","High","Low","Close","Volume"]].sort_values("Date", ascending=False), hide_index=True, use_container_width=True)
    st.download_button("下载模拟数据 CSV", primary.to_csv(index=False), "simulated_prices.csv", "text/csv")
elif page == "宏观经济数据 (真实)":
    st.subheader("世界银行宏观数据库 / World Development Indicators")
    st.caption("数据来源：World Bank — World Development Indicators；年度数据并非实时行情。")
    a,b,c=st.columns([2,2,1.5])
    countries=a.multiselect("国家", list(COUNTRIES), default=list(COUNTRIES)[:3])
    name=b.selectbox("指标", list(INDICATORS))
    years=c.slider("年份", 2000, 2025, (2010, 2024))
    indicator, unit = INDICATORS[name]
    st.markdown(f"[指标说明与元数据](https://data.worldbank.org/indicator/{indicator}) · [数据使用条款](https://data.worldbank.org/summary-terms-of-use)")
    if not countries:
        st.info("请选择至少一个国家。")
        st.stop()
    try:
        with st.spinner("正在读取 World Bank API…"):
            data=get_wdi(tuple(COUNTRIES[c] for c in countries), indicator, *years)
        if data.empty:
            st.info("该筛选条件暂无有效数据。")
        else:
            try:
                source = get_source(indicator)
            except Exception:
                source = "World Development Indicators（详细来源见指标元数据）"
            st.caption(f"The World Bank: World Development Indicators: {source}")
            chart=alt.Chart(data).mark_line(point=True).encode(x=alt.X("Year:O",title="年份"), y=alt.Y("Value:Q",title=f"{name} ({unit})", scale=alt.Scale(zero=False)), color="Country:N", tooltip=["Country:N","Year:O","Value:Q"]).properties(height=360)
            st.altair_chart(chart,use_container_width=True)
            st.dataframe(data,hide_index=True,use_container_width=True)
            st.caption("缺失观察值未填补；各国最新可得年份可能不同。来源不代表对本应用的认可。")
    except Exception:
        st.error("暂时无法获取世界银行数据。请稍后重试或调整筛选范围；不以模拟数据冒充真实数据。")
else:
    st.subheader("项目说明 / About")
    st.markdown("Finance Lab 是学习金融数据分析、Python 编程和宏观经济学的公开项目。全球市场页面使用 TradingView 官方嵌入组件；风险分析页面使用确定性模拟数据，宏观页面通过世界银行免费接口按需获取数据。")
    st.markdown("**公开版安全原则：** 不要求访问者输入账户或密码，不使用个人 Tushare Token，不展示真实 Tushare 行情。World Bank 数据按指标元数据和数据集许可使用并标注来源。")
    st.markdown("[World Bank WDI](https://databank.worldbank.org/source/world-development-indicators) · [数据使用条款](https://data.worldbank.org/summary-terms-of-use)")

st.divider()
st.caption("Eurus Finance Lab · 仅用于学习和展示，不提供交易功能。")
