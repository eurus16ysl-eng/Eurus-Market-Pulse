"""Eurus Market Pulse — bilingual financial research dashboard using real data."""
import json
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

import altair as alt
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
    "performance": L("指数、ETF与行业", "Indices, ETFs & Sectors"),
    "risk": L("市场风险与情绪", "Risk & Sentiment"),
    "rates": L("利率与债券", "Rates & Bonds"),
    "macro": L("通胀与就业", "Inflation & Employment"),
    "calendar": L("全球财经日历", "Economic Calendar"),
    "about": L("数据来源与说明", "Data Sources"),
}

with st.sidebar:
    st.header(L("市场数据", "Market Data"))
    page = st.radio(L("模块", "Module"), list(PAGES), format_func=PAGES.get, key="research_module")
    st.divider()
    st.caption(L("公开版 · 真实数据研究平台", "Public edition · Financial research dashboard"))
st.title(L("Eurus 市场脉搏", "Eurus Market Pulse"))
st.caption(L("全球金融市场与宏观经济数据平台", "Global Financial Markets & Macroeconomic Data"))

# These are provider-symbol identifiers, never downloaded from TradingView.
GLOBAL = [
    (L("美股与全球", "US & global"), ["FOREXCOM:SPXUSD","FOREXCOM:NSXUSD","FOREXCOM:DJI","INDEX:NKY","INDEX:DEU40","FOREXCOM:UKXGBP"]),
    (L("中国与香港", "China & HK"), ["SSE:000300","INDEX:HSI","SSE:513100"]),
    (L("美股ETF", "US ETFs"), ["NASDAQ:QQQ","AMEX:SPY","AMEX:VOO","AMEX:IWM"]),
    (L("外汇", "FX"), ["TVC:DXY","OANDA:USDCNH","OANDA:EURUSD","OANDA:USDJPY","FX:USDCAD"]),
    (L("商品与风险", "Commodities & risk"), ["TVC:VIX","OANDA:XAUUSD","TVC:USOIL","TVC:SILVER"]),
    (L("美股个股", "US stocks"), ["NASDAQ:AAPL","NASDAQ:NVDA","NASDAQ:MSFT","NASDAQ:TSLA","NASDAQ:AMZN"]),
    (L("数字资产", "Crypto"), ["BITSTAMP:BTCUSD","BITSTAMP:ETHUSD","CRYPTO:XRPUSD"]),
]
ETF_GROUPS = [
    (L("美国宽基与科技", "US broad market & tech"), ["AMEX:SPY","AMEX:VOO","NASDAQ:QQQ","AMEX:IWM"]),
    (L("中美跨境ETF", "US and China exposure"), ["NASDAQ:QQQ","SSE:513100","AMEX:FXI","AMEX:KWEB"]),
    (L("行业ETF", "Sector ETFs"), ["AMEX:XLK","AMEX:XLF","AMEX:XLE","AMEX:XLV","AMEX:XLY","AMEX:XLP","AMEX:XLI","AMEX:XLU","AMEX:XLB","AMEX:XLRE","AMEX:XLC"]),
    (L("债券与商品ETF", "Bond & commodity ETFs"), ["NASDAQ:TLT","NASDAQ:IEF","AMEX:GLD","AMEX:SLV","AMEX:USO"]),
]
RISK_GROUPS = [
    (L("风险代理指标", "Risk proxies"), ["TVC:VIX","TVC:DXY","AMEX:GLD","NASDAQ:TLT","AMEX:SPY"]),
    (L("数字资产", "Digital assets"), ["BITSTAMP:BTCUSD","BITSTAMP:ETHUSD"]),
]

TV_DOCS = "https://www.tradingview.com/widget-docs/faq/data/"
TV_MARKETS = "https://www.tradingview.com/widget-docs/markets/"
TREASURY_DOC = "https://home.treasury.gov/treasury-daily-interest-rate-xml-feed"
TREASURY_PAGE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve"
FNG_PAGE = "https://alternative.me/crypto/fear-and-greed-index/"
BLS_DOC = "https://www.bls.gov/developers/api_signature.htm"
BLS_RELEASE = "https://www.bls.gov/schedule/news_release/"

def tv_embed(widget, groups=None, extra="", height=600):
    locale = "zh_CN" if lang == "简体中文" else "en"
    tag = f"tv-{widget}"
    attributes = extra
    if groups:
        data = json.dumps([{"sectionName": name, "symbols": symbols} for name, symbols in groups], ensure_ascii=False)
        attributes += f" symbol-sectors='{data}'"
    code = f"""<style>html,body{{margin:0;padding:0;width:100%;height:100%}} {tag}{{display:block;width:100%;height:{height}px;}}</style>
<script type="module" src="https://widgets.tradingview-widget.com/w/{locale}/{tag}.js"></script>
<{tag} {attributes}></{tag}>"""
    components.html(code, height=height+22, scrolling=True)

def tv_note():
    st.caption(L("来源：TradingView 官方组件。报价实时性和可用性取决于供应商、交易所与市场时段；部分指数/商品为 CFD 或参考报价，不是交易所官方收盘值。本站不下载组件数据。",
                 "Source: official TradingView widgets. Availability and delays depend on providers, exchanges and market hours. Some index/commodity quotes are CFDs or reference prices, not official exchange closes. Widget data is not downloaded."))
    st.markdown(f"[{L('可用市场与权限','Available markets and rights')}]({TV_MARKETS}) · [{L('行情延迟说明','Data and delays')}]({TV_DOCS})")

def request_bytes(url, body=None, timeout=15):
    headers = {"User-Agent": "EurusMarketPulse/3.0 (educational research dashboard)", "Accept": "application/json, application/xml, text/xml, */*"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, data=body, headers=headers)
    with urlopen(req, timeout=timeout) as response:
        raw = response.read(6_000_001)
    if len(raw) > 6_000_000:
        raise ValueError("Response too large")
    return raw

def retrieved_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

def parse_fng(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Invalid sentiment response")
    rows = []
    for item in payload["data"]:
        try:
            value = int(item["value"])
            if not 0 <= value <= 100:
                continue
            stamp = pd.to_datetime(int(item["timestamp"]), unit="s", utc=True).tz_convert(None)
            rows.append({"Date": stamp.normalize(), "Score": value, "Classification": str(item.get("value_classification", ""))})
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    if not rows:
        raise ValueError("No valid sentiment observations")
    return pd.DataFrame(rows).drop_duplicates("Date").sort_values("Date").reset_index(drop=True)

@st.cache_data(ttl=3600, max_entries=2, show_spinner=False)
def get_fng():
    payload = json.loads(request_bytes("https://api.alternative.me/fng/?limit=365&format=json"))
    return parse_fng(payload), retrieved_now()

MATURITIES = {
    "BC_1MONTH": "1M", "BC_3MONTH": "3M", "BC_6MONTH": "6M", "BC_1YEAR": "1Y",
    "BC_2YEAR": "2Y", "BC_3YEAR": "3Y", "BC_5YEAR": "5Y", "BC_7YEAR": "7Y",
    "BC_10YEAR": "10Y", "BC_20YEAR": "20Y", "BC_30YEAR": "30Y",
}
ORDER = list(MATURITIES.values())

def parse_treasury(raw):
    root = ET.fromstring(raw)
    rows = []
    for props in root.iter():
        if props.tag.rsplit("}",1)[-1].lower() != "properties":
            continue
        fields = {v.tag.rsplit("}",1)[-1].upper(): v.text for v in props}
        day = pd.to_datetime(fields.get("NEW_DATE") or fields.get("INDEX_DATE"), errors="coerce")
        if pd.isna(day):
            continue
        row = {"Date": pd.Timestamp(day).tz_localize(None).normalize()}
        for key, name in MATURITIES.items():
            row[name] = pd.to_numeric(fields.get(key), errors="coerce")
        if any(pd.notna(row[key]) for key in ORDER):
            rows.append(row)
    if not rows:
        raise ValueError("No yield curve observations")
    return pd.DataFrame(rows).drop_duplicates("Date").sort_values("Date").reset_index(drop=True)

@st.cache_data(ttl=21600, max_entries=4, show_spinner=False)
def get_treasury(year):
    query = urlencode({"data":"daily_treasury_yield_curve","field_tdr_date_value":year})
    url = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?" + query
    return parse_treasury(request_bytes(url)), retrieved_now()

BLS_SERIES = ["CUUR0000SA0","CUUR0000SA0L1E","LNS14000000","CES0000000001"]

def parse_bls(payload):
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError("BLS request not successful")
    rows = []
    for series in payload.get("Results", {}).get("series", []):
        sid = series.get("seriesID")
        if sid not in BLS_SERIES:
            continue
        for item in series.get("data", []):
            period = str(item.get("period",""))
            if not period.startswith("M") or period[1:] not in [f"{m:02d}" for m in range(1,13)]:
                continue
            try:
                dt = pd.Timestamp(year=int(item["year"]), month=int(period[1:]), day=1)
                value = float(item["value"])
                if pd.notna(value):
                    rows.append({"Date":dt,"Series":sid,"Value":value})
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
    if not rows:
        raise ValueError("No monthly observations")
    df = pd.DataFrame(rows).pivot_table(index="Date",columns="Series",values="Value",aggfunc="last").sort_index()
    # Monthly reindex prevents gaps from being silently treated as consecutive observations.
    df = df.reindex(pd.date_range(df.index.min(), df.index.max(), freq="MS"))
    df.index.name = "Date"
    out = pd.DataFrame(index=df.index)
    for code, name in [(BLS_SERIES[0],"CPI"), (BLS_SERIES[1],"Core CPI")]:
        if code in df:
            out[name] = (df[code] / df[code].shift(12) - 1) * 100
    if BLS_SERIES[2] in df:
        out["Unemployment"] = df[BLS_SERIES[2]]
    if BLS_SERIES[3] in df:
        out["Payroll change"] = df[BLS_SERIES[3]].diff()
    return out

@st.cache_data(ttl=21600, max_entries=2, show_spinner=False)
def get_bls():
    end = date.today().year
    body = json.dumps({"seriesid": BLS_SERIES, "startyear": str(end-3), "endyear": str(end)}).encode()
    payload = json.loads(request_bytes("https://api.bls.gov/publicAPI/v1/timeseries/data/", body=body, timeout=20))
    return parse_bls(payload), retrieved_now()

def line_chart(data, columns, units, title=None, domain=None):
    # Use explicit dates and localized labels; missing observations stay missing.
    d = data[columns].copy().reset_index()
    first = d.columns[0]
    d = d.rename(columns={first:"Date"})
    long = d.melt(id_vars="Date", var_name="Series", value_name="Value").dropna(subset=["Value"])
    scale = alt.Scale(domain=domain, zero=False) if domain is not None else alt.Scale(zero=False)
    chart = alt.Chart(long).mark_line().encode(
        x=alt.X("Date:T", title=L("观察日期","Observation date")),
        y=alt.Y("Value:Q", title=units, scale=scale),
        color=alt.Color("Series:N", title=L("指标","Indicator")),
        tooltip=[alt.Tooltip("Date:T",title=L("日期","Date"),format="%Y-%m-%d"),
                 alt.Tooltip("Series:N",title=L("指标","Indicator")),alt.Tooltip("Value:Q",title=units,format=".2f")]
    ).properties(height=290, **({"title":title} if title else {}))
    st.altair_chart(chart,use_container_width=True)

def unavailable(zh, en, link, label):
    st.warning(L(zh,en))
    st.markdown(f"[{label}]({link})")

if page == "market":
    st.subheader(L("全球市场行情","Global Market Monitor"))
    st.caption(L("选择任一市场及标的查看最新报价和不同时间范围的历史走势。","Select a market and symbol for the latest available quote and chart across time ranges."))
    tv_embed("market-overview",GLOBAL,height=590)
    tv_note()

elif page == "performance":
    st.subheader(L("指数与ETF表现","Index & ETF Performance"))
    view=st.radio(L("数据视图","Data view"),["performance","overview"],format_func=lambda x:L("多周期涨跌","Multi-period performance") if x=="performance" else L("最新价格与开高低收","Quotes & OHLC"),horizontal=True,key="perf_view")
    st.caption(L("比较相同资产类别与行业的涨跌；价格收益未必等同于含分红总收益，币种与交易时间不同。","Compare market and sector price changes. Price performance may exclude distributions, and currencies and trading hours differ."))
    tv_embed("market-data",GLOBAL[:2]+ETF_GROUPS,extra='view="performance"' if view=="performance" else '',height=650)
    tv_note()
    st.subheader(L("标普500行业热力图","S&P 500 Sector Heatmap"))
    st.caption(L("方块大小对应市值，颜色表示当日价格涨跌。可按行业观察市场内部强弱，颜色不代表买卖建议。","Block size represents market cap; color represents daily price change. Use sectors to observe market breadth; colors do not represent trade recommendations."))
    tv_embed("heatmap",extra='heatmap-type="stock" data-source="SPX500" grouping="sector" block-size="market_cap_basic" block-color="change"',height=600)
    tv_note()

elif page == "risk":
    st.subheader(L("市场风险与情绪","Market Risk & Sentiment"))
    st.markdown(L("**VIX** 衡量标普500期权隐含的未来约30天预期波动率；越高表示市场预期波动越大，而不一定意味着股价会下跌。","**VIX** measures approximately 30-day expected S&P 500 volatility implied by options. A higher value indicates higher expected volatility, not a certain equity decline."))
    tv_embed("market-overview",RISK_GROUPS,height=540)
    st.caption(L("TVC:VIX 为 TradingView 风险指标参考报价；如需官方值请访问 Cboe。美元、黄金、债券ETF仅为风险观察维度，不是恐惧贪婪评分。","TVC:VIX is a TradingView reference quote. Visit Cboe for the official index. USD, gold and bonds are risk-monitoring dimensions, not a fear/greed score."))
    st.markdown(f"[{L('Cboe 官方 VIX','Official Cboe VIX')}](https://www.cboe.com/tradable_products/vix/) · [{L('CNN 美股恐惧贪婪指数（外部链接）','CNN stock-market Fear & Greed (external)')}](https://www.cnn.com/markets/fear-and-greed)")
    tv_note()
    st.divider()
    st.subheader(L("加密市场恐惧与贪婪指数","Crypto Fear & Greed Index"))
    st.caption(L("0–100分；该指数主要描述比特币市场情绪，并非美股或A股恐惧指数。数据每日更新。","0–100 score, primarily reflecting Bitcoin market sentiment, not equity sentiment. Updated daily."))
    try:
        with st.spinner(L("读取真实情绪数据…","Loading real sentiment data…")):
            sentiment, fetched=get_fng()
        newest=sentiment.iloc[-1]
        classes={"Extreme Fear":"极度恐惧","Fear":"恐惧","Neutral":"中性","Greed":"贪婪","Extreme Greed":"极度贪婪"}
        condition=classes.get(newest.Classification,newest.Classification) if lang=="简体中文" else newest.Classification
        a,b,c=st.columns(3)
        a.metric(L("最新分数","Latest score"),f"{int(newest.Score)} / 100")
        b.metric(L("情绪分类","Classification"),condition or "—")
        c.metric(L("观察日期 (UTC)","Observation date (UTC)"),newest.Date.strftime("%Y-%m-%d"))
        st.caption(f"{L('来源','Source')}: Alternative.me · {L('获取时间','Retrieved')}: {fetched}")
        days=st.selectbox(L("历史窗口","History window"),[30,90,180,365],index=1,key="fng_window")
        display=sentiment.tail(days).set_index("Date").rename(columns={"Score":L("情绪分数","Sentiment score")})
        line_chart(display,[L("情绪分数","Sentiment score")],L("分数（0–100）","Score (0–100)"),domain=[0,100])
        st.markdown(f"[Alternative.me — {L('原始数据及方法','Original data and methodology')}]({FNG_PAGE})")
    except Exception:
        unavailable("情绪数据暂不可用，不以人工值或模拟数据填补。","Sentiment data is temporarily unavailable. No simulated data are substituted.",FNG_PAGE,"Alternative.me")

elif page == "rates":
    st.subheader(L("美国国债收益率与期限结构","US Treasury Yields & Term Structure"))
    st.caption(L("美国财政部每个交易日公布的平价收益率，单位为%。期限利差以基点（bp）表示；100bp = 1个百分点。","Daily US Treasury par yields in percent. Yield spreads are shown in basis points: 100 bp = 1 percentage point."))
    st.markdown(f"[{L('美国财政部官方数据','US Treasury official data')}]({TREASURY_PAGE}) · [{L('接口说明','API documentation')}]({TREASURY_DOC}) · [{L('纽约联储有效联邦基金利率','New York Fed effective federal funds rate')}](https://www.newyorkfed.org/markets/reference-rates/effr)")
    try:
        year=date.today().year
        with st.spinner(L("更新收益率曲线…","Loading yield curve…")):
            try:
                data,fetched=get_treasury(year)
            except Exception:
                data,fetched=get_treasury(year-1)
            # Fetch previous calendar year only if the current-year history is short.
            if len(data)<80 and data.Date.max().year == year:
                try:
                    prior,_=get_treasury(year-1)
                    data=pd.concat([prior,data]).drop_duplicates("Date").sort_values("Date")
                except Exception:
                    pass
        data=data.sort_values("Date")
        latest=data.iloc[-1]
        spread=(data["10Y"]-data["2Y"])*100
        cards=st.columns(4)
        for slot, maturity in zip(cards[:3],["3M","2Y","10Y"]):
            slot.metric(L(f"{maturity} 国债收益率",f"{maturity} Treasury yield"),f"{latest[maturity]:.2f}%" if pd.notna(latest[maturity]) else "—")
        cards[3].metric(L("10Y−2Y 利差","10Y−2Y spread"),f"{spread.iloc[-1]:.0f} bp" if pd.notna(spread.iloc[-1]) else "—")
        st.caption(f"{L('观察日期','Observation date')}: {latest.Date:%Y-%m-%d} · {L('获取时间','Retrieved')}: {fetched} · US Treasury")
        if (pd.Timestamp(date.today())-latest.Date).days > 7:
            st.warning(L("最新可得观察日期已超过7天，请核对官方披露；这里不标记为实时。","Latest available observation is more than 7 days old. Check the official source; this is not real-time."))
        curve=pd.DataFrame({"Maturity":ORDER,"Yield":[latest[k] for k in ORDER]}).dropna()
        st.markdown(L("#### 最新收益率曲线","#### Latest yield curve"))
        st.altair_chart(alt.Chart(curve).mark_line(point=True).encode(x=alt.X("Maturity:O",sort=ORDER,title=L("期限","Maturity")),
            y=alt.Y("Yield:Q",title=L("收益率 %","Yield %"),scale=alt.Scale(zero=False)),tooltip=["Maturity","Yield"]).properties(height=270),use_container_width=True)
        st.markdown(L("#### 历史利率与期限利差","#### Historical yields & spread"))
        view=data.set_index("Date")
        line_chart(view,["3M","2Y","10Y","30Y"],L("收益率 %","Yield %"))
        spread_df=pd.DataFrame({L("10Y−2Y 利差","10Y−2Y spread"):spread.to_numpy()},index=data.Date)
        line_chart(spread_df,list(spread_df.columns),L("基点","Basis points"))
        st.caption(L("利差为负称为收益率曲线倒挂。它反映期限结构，并不是衰退或价格变化的确定预测。","A negative spread is called an inverted yield curve. It describes term structure, not a guaranteed forecast of recession or asset prices."))
        with st.expander(L("查看原始数值","Inspect underlying observations")):
            st.dataframe(data.sort_values("Date",ascending=False),hide_index=True,use_container_width=True)
    except Exception:
        unavailable("国债收益率接口当前无法读取，请从财政部官方数据查看。","Treasury API is temporarily unavailable; consult the official source.",TREASURY_PAGE,L("财政部每日国债收益率","US Treasury daily yields"))

elif page == "macro":
    st.subheader(L("美国通胀与就业指标","US Inflation & Employment Indicators"))
    st.caption(L("美国劳工统计局（BLS）月度数据。CPI及核心CPI计算未季调同比变化；失业率与非农就业人数变化使用季调序列。观察月份不等于发布日期，数据可能修订。","Monthly BLS data. Headline and core CPI are calculated as NSA year-over-year changes; unemployment and payroll changes use SA series. Observation months differ from release dates and data may be revised."))
    st.markdown(f"[{L('BLS 数据接口','BLS data API')}]({BLS_DOC}) · [{L('BLS 发布日历','BLS release calendar')}]({BLS_RELEASE}) · [{L('中国国家统计局','China National Bureau of Statistics')}](https://www.stats.gov.cn/)")
    try:
        with st.spinner(L("读取最新通胀及就业数据…","Loading the latest inflation and employment data…")):
            macro,fetched=get_bls()
        names={"CPI":L("CPI 同比","Headline CPI YoY"),"Core CPI":L("核心CPI 同比","Core CPI YoY"),
               "Unemployment":L("失业率","Unemployment rate"),"Payroll change":L("非农就业月变化","Monthly payroll change")}
        cols=st.columns(4)
        for col,(key,label) in zip(cols,names.items()):
            observations=macro[key].dropna() if key in macro else pd.Series(dtype=float)
            if observations.empty:
                col.metric(label,"—")
            else:
                value=observations.iloc[-1]
                col.metric(label, f"{value:+,.0f}k" if key=="Payroll change" else f"{value:.2f}%")
                col.caption(f"{L('观察月','Observation month')}: {observations.index[-1]:%Y-%m}")
        st.caption(f"{L('来源','Source')}: U.S. Bureau of Labor Statistics · {L('获取时间','Retrieved')}: {fetched}")
        display=macro.rename(columns=names)
        inflation=[names[key] for key in ("CPI","Core CPI") if key in macro and macro[key].notna().any()]
        if inflation:
            st.markdown(L("#### CPI与核心CPI同比","#### CPI and Core CPI YoY"))
            line_chart(display,inflation,L("同比 %","YoY %"))
        if "Unemployment" in macro and macro.Unemployment.notna().any():
            st.markdown(L("#### 失业率","#### Unemployment Rate"))
            line_chart(display,[names["Unemployment"]],"%")
        if "Payroll change" in macro and macro["Payroll change"].notna().any():
            st.markdown(L("#### 非农就业人数月度变化","#### Monthly Change in Nonfarm Payrolls"))
            chart_data=macro[["Payroll change"]].dropna().reset_index()
            st.altair_chart(alt.Chart(chart_data).mark_bar().encode(x=alt.X("Date:T",title=L("月份","Month")),
                y=alt.Y("Payroll change:Q",title=L("千人","Thousands of jobs")),color=alt.condition(alt.datum["Payroll change"]>=0,alt.value("#28977f"),alt.value("#c45258")),
                tooltip=[alt.Tooltip("Date:T",format="%Y-%m"),alt.Tooltip("Payroll change:Q",title=L("千人","Thousands"))]).properties(height=280),use_container_width=True)
        st.caption(L("CPI同比 = 当月指数 / 上年同月指数 − 1；非农就业月变化 = 本月就业人数减上月。缺失值不插补。","CPI YoY = current month index / same month last year − 1. Payroll change = current minus prior month employment. Missing observations are not filled."))
    except Exception:
        unavailable("宏观接口当前未返回有效数据，查看官方发布，不使用模拟数据。","The macro API did not return valid data. Check official releases; no simulated values are used.",BLS_RELEASE,L("BLS 官方发布日历","BLS release calendar"))
    st.markdown(L("中国、加拿大、日本及其他经济体的政策会议、CPI、PMI等事件可在左侧全球财经日历中查看。","Use the Economic Calendar for policy meetings, CPI, PMI and other releases in China, Canada, Japan and other economies."))

elif page == "calendar":
    st.subheader(L("全球财经日历","Global Economic Calendar"))
    st.caption(L("查看各经济体宏观发布、央行利率决议和重要事件，通过日期、国家/货币、重要性筛选。实际值、预期值和前值必须区分。","Monitor macro releases, central-bank decisions and key events. Filter by date, country/currency and importance; distinguish actual, forecast and previous values."))
    tv_embed("economic-calendar",height=650)
    st.markdown(f"[{L('BLS 官方日历','BLS release calendar')}]({BLS_RELEASE}) · [{L('美联储 FOMC 会议日程','Federal Reserve FOMC calendar')}](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)")
    tv_note()

else:
    st.subheader(L("数据来源、频率与定义","Data Sources, Frequency & Definitions"))
    st.dataframe(pd.DataFrame([
        [L("市场报价、指数、ETF、行业","Market quotes, indices, ETFs, sectors"),"TradingView",L("实时或延迟（视授权）","Real-time or delayed, subject to rights")],
        [L("加密恐惧贪婪指数","Crypto Fear & Greed"),"Alternative.me",L("每日","Daily")],
        [L("国债收益率","Treasury yields"),"U.S. Treasury",L("交易日","Business days")],
        [L("CPI、就业与失业","CPI, employment and unemployment"),"U.S. BLS",L("每月","Monthly")],
        [L("财经日历","Economic calendar"),"TradingView",L("按事件更新","Event-driven")],
    ],columns=[L("数据","Dataset"),L("来源","Source"),L("更新频率","Frequency")]),hide_index=True,use_container_width=True)
    st.markdown(L("**数据原则：** 真实来源、公开授权、清晰标注日期；未获取的数据保持缺失。无模拟市场价格、无个人 Tushare Token、无买卖信号、无账户或密码。",
                  "**Data principles:** Real sources with public display rights and explicit observation dates. Unavailable observations remain missing. No simulated prices, private Tushare tokens, trade signals, accounts or passwords."))
    st.markdown(f"[TradingView]({TV_MARKETS}) · [Alternative.me]({FNG_PAGE}) · [US Treasury]({TREASURY_DOC}) · [BLS]({BLS_DOC})")
st.divider()
st.caption(L("Eurus 市场脉搏 · 仅用于研究和展示，不提供交易功能。","Eurus Market Pulse · Research and educational use; no trading functionality."))
