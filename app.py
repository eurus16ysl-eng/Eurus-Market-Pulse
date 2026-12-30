"""Eurus Market Pulse — bilingual public educational dashboard, no private credentials."""
import json
from urllib.parse import urlencode
from urllib.request import urlopen

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Eurus Market Pulse", page_icon="📈", layout="wide")
with st.sidebar:
    lang = st.radio("语言 / Language", ["简体中文", "English"], horizontal=True, key="language")

def L(zh, en):
    return zh if lang == "简体中文" else en

PAGES = {
    "market": L("全球市场行情", "Global Market Monitor"),
    "risk": L("股票与风险分析（模拟）", "Stock & Risk Analytics (Simulated)"),
    "macro": L("宏观经济数据（真实）", "Macroeconomic Data (Real)"),
    "about": L("项目与数据说明", "About & Data Sources"),
}
SYMBOLS = {
    "tech": (7, 0.0007, 0.017), "consumer": (22, 0.0004, 0.012), "broad": (41, 0.0003, 0.009),
}
SYMBOL_NAMES = {
    "tech": L("科技组合示例", "Tech portfolio example"),
    "consumer": L("消费组合示例", "Consumer portfolio example"),
    "broad": L("宽基组合示例", "Broad market portfolio example"),
}
COUNTRIES = {"CHN": L("中国","China"), "USA": L("美国","United States"), "CAN": L("加拿大","Canada"), "IND": L("印度","India")}
COUNTRY_NAMES = {"China": COUNTRIES["CHN"], "United States": COUNTRIES["USA"], "Canada": COUNTRIES["CAN"], "India": COUNTRIES["IND"]}
INDICATORS = {
    "gdp_growth": ("NY.GDP.MKTP.KD.ZG", "%", L("实际 GDP 增长率", "Real GDP growth")),
    "gdp_pc": ("NY.GDP.PCAP.CD", "USD", L("人均 GDP（现价美元）", "GDP per capita (current USD)")),
    "life": ("SP.DYN.LE00.IN", L("年","years"), L("预期寿命", "Life expectancy")),
}
PRICE_COLS = {"Date": L("日期","Date"), "Open": L("开盘价","Open"), "High": L("最高价","High"),
              "Low": L("最低价","Low"), "Close": L("收盘价","Close"), "Volume": L("成交量","Volume")}

with st.sidebar:
    st.header(L("市场数据", "Market Data"))
    page = st.radio(L("模块", "Module"), list(PAGES), format_func=PAGES.get, key="module")
    st.divider()
    st.caption(L("公开版 · 教育与作品展示项目", "Public edition · Educational portfolio project"))

st.title(L("Eurus 市场脉搏", "Eurus Market Pulse"))
st.caption(L("全球金融市场与宏观经济数据平台", "Global Financial Markets & Macroeconomic Data"))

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

def market_embed():
    locale = "zh_CN" if lang == "简体中文" else "en"
    groups = [
        (L("美股与全球", "US & global"), ["FOREXCOM:SPXUSD","FOREXCOM:NSXUSD","FOREXCOM:DJI","FOREXCOM:UKXGBP"]),
        (L("中国与香港", "China & HK"), ["SSE:000300","INDEX:HSI","SSE:513100"]),
        ("ETF", ["NASDAQ:QQQ","AMEX:SPY","SSE:513100"]),
        (L("外汇", "FX"), ["TVC:DXY","OANDA:USDCNH","OANDA:EURUSD","OANDA:USDJPY"]),
        (L("风险与商品", "Risk & commodities"), ["TVC:VIX","OANDA:XAUUSD","TVC:USOIL","TVC:SILVER"]),
        (L("美股个股", "US stocks"), ["NASDAQ:AAPL","NASDAQ:NVDA","NASDAQ:TSLA","NASDAQ:ADBE"]),
        (L("数字资产", "Crypto"), ["BITSTAMP:BTCUSD","BITSTAMP:ETHUSD","CRYPTO:XRPUSD"]),
    ]
    sectors = json.dumps([{"sectionName": title, "symbols": symbols} for title, symbols in groups], ensure_ascii=False)
    return """<style>html,body{margin:0;padding:0;width:100%;height:100%;} tv-market-overview{display:block;width:100%;height:590px;}</style>""" + f"""
<script type="module" src="https://widgets.tradingview-widget.com/w/{locale}/tv-market-overview.js"></script>
<tv-market-overview symbol-sectors='{sectors}'></tv-market-overview>"""

if page == "market":
    st.subheader(L("全球市场行情", "Global Market Monitor"))
    st.caption(L("行情由 TradingView 官方组件直接提供；交易所、经纪商报价及市场时段会影响数据延迟。并非所有标的均支持网站展示。",
                 "Market quotes are provided by the official TradingView widget. Availability and delays depend on exchanges, quote providers and market hours."))
    st.markdown(L("选择市场分类，点击任一标的查看走势。", "Choose a market category and select a symbol to view its price chart."))
    components.html(market_embed(), height=620, scrolling=True)
    st.caption(L("FOREXCOM 指数报价、TVC 商品及部分风险指标属于参考报价或 CFD，并非交易所官方指数或期货结算价。USD/CNH 是离岸人民币。",
                 "FOREXCOM index quotes, TVC commodities and some risk indicators are reference or CFD quotes, not official exchange index values or futures settlements. USD/CNH refers to offshore renminbi."))
    st.markdown(L("[TradingView 官方行情](https://www.tradingview.com/markets/) · [可用市场及数据授权](https://www.tradingview.com/widget-docs/markets/) · [数据延迟说明](https://www.tradingview.com/widget-docs/faq/data/)",
                  "[TradingView markets](https://www.tradingview.com/markets/) · [Available markets and data rights](https://www.tradingview.com/widget-docs/markets/) · [Data and delays](https://www.tradingview.com/widget-docs/faq/data/)"))
    st.caption(L("组件由访问者浏览器直接加载；若未显示行情，请检查网络或使用官方链接。本站不下载或转售组件数据。",
                 "The widget loads in your browser. If it does not display quotes, check your connection or use the official links. This site does not download or redistribute widget data."))

elif page == "risk":
    st.subheader(L("股票走势与风险", "Stock Price & Risk Analytics"))
    st.warning(L("教学模拟数据：所有价格、成交量与组合名称均为程序生成，并非真实股票行情。",
                 "Educational simulation: all prices, volumes and portfolio names are generated examples, not actual market quotes."))
    a,b = st.columns([2,1])
    names = a.multiselect(L("选择模拟组合", "Select simulated portfolios"), list(SYMBOLS), default=list(SYMBOLS)[:2], format_func=SYMBOL_NAMES.get, key="risk_portfolios")
    length = b.selectbox(L("观测窗口（交易日）", "Window (trading days)"), [60, 120, 250, 500, 750], index=2, key="risk_window")
    if not names:
        st.info(L("至少选择一个模拟组合。", "Select at least one simulated portfolio."))
        st.stop()
    selected = {name: simulated_prices(name).tail(length).copy() for name in names}
    primary = selected[names[0]]
    cumul, vol, mdd, dd = analytics(primary)
    x,y,z,w = st.columns(4)
    x.metric(L("最后收盘价（模拟）","Latest close (simulated)"), f"{primary.Close.iloc[-1]:.2f}")
    y.metric(L("累计价格变化","Cumulative price change"), f"{cumul:.1%}")
    z.metric(L("年化波动率","Annualized volatility"), f"{vol:.1%}")
    w.metric(L("最大回撤","Maximum drawdown"), f"{mdd:.1%}")
    st.caption(L("指标针对首个选定组合。年化波动率假设每年252个交易日；模拟价格变化未计交易费用。",
                 "Metrics refer to the first selected portfolio. Annualized volatility assumes 252 trading days per year; simulated returns exclude transaction costs."))
    st.markdown(L("#### K线图与均线","#### Candlestick & Moving Average"))
    primary["SMA20"] = primary.Close.rolling(20).mean()
    up, down = L("上涨","Up"), L("下跌","Down")
    primary["Rising"] = np.where(primary.Close >= primary.Open, up, down)
    base = alt.Chart(primary).encode(x=alt.X("Date:T", title=PRICE_COLS["Date"]), color=alt.Color("Rising:N", scale=alt.Scale(domain=[up, down], range=["#d15b56", "#369381"]), title=L("方向","Direction")))
    wick = base.mark_rule().encode(y=alt.Y("Low:Q", scale=alt.Scale(zero=False), title=L("模拟价格","Simulated price")), y2="High:Q")
    tips = [alt.Tooltip("Date:T", title=PRICE_COLS["Date"])] + [alt.Tooltip(f"{c}:Q", title=PRICE_COLS[c], format=".2f") for c in ["Open","High","Low","Close"]]
    candle = base.mark_bar(size=4).encode(y=alt.Y("Open:Q", scale=alt.Scale(zero=False)), y2="Close:Q", tooltip=tips)
    ma = alt.Chart(primary).mark_line(color="#557cc5").encode(x=alt.X("Date:T", title=PRICE_COLS["Date"]), y=alt.Y("SMA20:Q", title="SMA20"))
    st.altair_chart((wick+candle+ma).properties(height=330), use_container_width=True)
    st.markdown(L("#### 成交量","#### Volume"))
    st.altair_chart(base.mark_bar().encode(y=alt.Y("Volume:Q", title=L("模拟成交量","Simulated volume"))).properties(height=140), use_container_width=True)
    st.markdown(L("#### 同一起点的组合比较","#### Indexed Performance (Base 100)"))
    compare = pd.DataFrame({SYMBOL_NAMES[n]: d.set_index("Date").Close / d.Close.iloc[0] * 100 for n,d in selected.items()})
    compare.index.name = PRICE_COLS["Date"]
    st.line_chart(compare)
    st.markdown(L("#### 回撤","#### Drawdown"))
    drawdown = pd.DataFrame({L("回撤 %","Drawdown %"): dd.to_numpy()*100}, index=primary.Date)
    drawdown.index.name = PRICE_COLS["Date"]
    st.area_chart(drawdown)
    display_prices = primary[["Date","Open","High","Low","Close","Volume"]].rename(columns=PRICE_COLS)
    st.dataframe(display_prices.sort_values(PRICE_COLS["Date"], ascending=False), hide_index=True, use_container_width=True)
    st.download_button(L("下载模拟数据 CSV","Download simulated data CSV"), display_prices.to_csv(index=False), "simulated_prices.csv", "text/csv")

elif page == "macro":
    st.subheader(L("世界银行宏观数据库","World Bank Macroeconomic Data"))
    st.caption(L("来源：世界银行 WDI；年度数据并非实时行情。", "Source: World Bank WDI. Annual observations are not real-time market data."))
    a,b,c=st.columns([2,2,1.5])
    countries=a.multiselect(L("国家","Countries"), list(COUNTRIES), default=list(COUNTRIES)[:3], format_func=COUNTRIES.get, key="macro_countries")
    name=b.selectbox(L("指标","Indicator"), list(INDICATORS), format_func=lambda n: INDICATORS[n][2], key="macro_indicator")
    years=c.slider(L("年份","Years"), 2000, 2025, (2010, 2024), key="macro_years")
    indicator, unit, title = INDICATORS[name]
    st.markdown(f"[{L('指标说明与元数据','Indicator metadata')}](https://data.worldbank.org/indicator/{indicator}) · [{L('数据使用条款','Data terms of use')}](https://data.worldbank.org/summary-terms-of-use)")
    if not countries:
        st.info(L("请选择至少一个国家。","Select at least one country."))
        st.stop()
    try:
        with st.spinner(L("正在读取 World Bank API…","Retrieving data from the World Bank API…")):
            data=get_wdi(tuple(countries), indicator, *years)
        if data.empty:
            st.info(L("该筛选条件暂无有效数据。","No observations match these filters."))
        else:
            try:
                source = get_source(indicator)
            except Exception:
                source = "World Development Indicators"
            st.caption(f"{L('世界银行：世界发展指标','The World Bank: World Development Indicators')}: {source}")
            data = data.copy()
            data["Country"] = data["Country"].map(lambda val: COUNTRY_NAMES.get(val, val))
            field_names = {"Country": L("国家","Country"), "Year": L("年份","Year"), "Value": L("数值","Value")}
            chart=alt.Chart(data).mark_line(point=True).encode(
                x=alt.X("Year:O",title=field_names["Year"]),
                y=alt.Y("Value:Q",title=f"{title} ({unit})",scale=alt.Scale(zero=False)),
                color=alt.Color("Country:N", title=field_names["Country"]),
                tooltip=[alt.Tooltip(f"{n}:{kind}", title=field_names[n]) for n,kind in [("Country","N"),("Year","O"),("Value","Q")]]).properties(height=360)
            st.altair_chart(chart,use_container_width=True)
            st.dataframe(data.rename(columns=field_names),hide_index=True,use_container_width=True)
            st.caption(L("缺失观察值未填补；各国最新可得年份可能不同。来源不代表对本应用的认可。",
                         "Missing values are not imputed. The latest available year may vary by country. Attribution does not imply endorsement."))
    except Exception:
        st.error(L("暂时无法获取世界银行数据。请稍后重试或调整筛选范围；不以模拟数据冒充真实数据。",
                   "World Bank data is temporarily unavailable. Try again later or adjust the filters. Simulated data will never replace real observations."))

else:
    st.subheader(L("项目与数据说明","About & Data Sources"))
    st.markdown(L("Eurus 市场脉搏是学习金融数据分析、Python 编程和宏观经济学的公开项目。全球行情来自 TradingView 官方组件；风险分析使用模拟数据；宏观经济数据通过世界银行 API 获取。",
                  "Eurus Market Pulse is a public educational project exploring financial data analysis, Python and macroeconomics. Market quotes come from official TradingView widgets; risk analytics use simulated data; macroeconomic observations are retrieved through the World Bank API."))
    st.markdown(L("**公开版安全原则：** 不要求访问者输入账户或密码，不使用个人 Tushare Token，不展示真实 Tushare 行情。世界银行数据按指标元数据与数据集许可使用并标注来源。",
                  "**Public-edition safety:** No accounts or passwords are required from visitors. No personal Tushare token or Tushare market quotes are used. World Bank data is attributed and used under the applicable dataset terms and metadata."))
    st.markdown(L("[TradingView 官网](https://www.tradingview.com/markets/) · [世界银行 WDI](https://databank.worldbank.org/source/world-development-indicators) · [数据使用条款](https://data.worldbank.org/summary-terms-of-use)",
                  "[TradingView markets](https://www.tradingview.com/markets/) · [World Bank WDI](https://databank.worldbank.org/source/world-development-indicators) · [Data terms of use](https://data.worldbank.org/summary-terms-of-use)"))

st.divider()
st.caption(L("Eurus 市场脉搏 · 仅用于学习和展示，不提供交易功能。", "Eurus Market Pulse · Educational use only; no trading functionality."))
