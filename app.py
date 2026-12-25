# ==========================================
# 0. 上帝模式补丁：拯救 Python 3.14 的全局依赖
# ==========================================
import sys
import builtins
builtins.sys = sys 

import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time
import re
import datetime

# ==========================================
# 1. 网页全局配置 & Session State 初始化
# ==========================================
st.set_page_config(page_title="全球学术前沿雷达", page_icon="📡", layout="wide")
st.markdown("""<style>.stApp {background:#f3f7f7;color:#173447;} header[data-testid="stHeader"] {background:rgba(243,247,247,.96);} [data-testid="stMainBlockContainer"] {max-width:1600px;padding-top:5rem;padding-bottom:4rem;} section[data-testid="stSidebar"] {background:#fff;border-right:1px solid #dce8e8;} section[data-testid="stSidebar"] h2 {font-size:1.1rem;color:#183c4b;} h2,h3 {color:#183c4b;} .radar-hero {position:relative;overflow:hidden;border-radius:22px;padding:2.25rem 2.5rem;background:radial-gradient(circle at 85% 15%,#1a6670 0,transparent 40%),linear-gradient(125deg,#102f42,#15515a);box-shadow:0 16px 38px rgba(18,61,70,.16);} .hero-copy {position:relative;z-index:1;max-width:65%;} .hero-kicker {color:#8ddbd1;font-size:.72rem;font-weight:800;letter-spacing:.16em;} .radar-hero h1 {color:#fff;font-size:clamp(2rem,3vw,3rem);letter-spacing:-.035em;line-height:1.17;margin:.8rem 0 .65rem;padding:0;} .hero-intro {color:#d2e9e6;font-size:1.05rem;line-height:1.6;margin:0;} .hero-tags {display:flex;flex-wrap:wrap;gap:.5rem;margin-top:1.3rem;} .hero-tags span {color:#d4efeb;border:1px solid rgba(183,234,225,.3);background:rgba(255,255,255,.06);border-radius:999px;padding:.3rem .75rem;font-size:.76rem;} .radar-rings {position:absolute;right:3%;top:50%;transform:translateY(-50%);width:19rem;height:19rem;border:1px solid rgba(151,225,215,.28);border-radius:50%;background:repeating-radial-gradient(circle,transparent 0 37px,rgba(151,225,215,.22) 38px 39px),linear-gradient(transparent 49.7%,rgba(151,225,215,.2) 50%,transparent 50.3%),linear-gradient(90deg,transparent 49.7%,rgba(151,225,215,.2) 50%,transparent 50.3%);} .radar-rings:after {content:"";position:absolute;left:68%;top:29%;width:9px;height:9px;border-radius:50%;background:#a5eee1;box-shadow:0 0 0 8px rgba(165,238,225,.12),0 0 22px #80e8d8;} [data-testid="stMetric"] {background:#fff;border:1px solid #dce8e8;border-radius:16px;padding:1.1rem 1.25rem;box-shadow:0 6px 22px rgba(22,63,70,.05);} [data-testid="stMetricValue"] {color:#145b61;} [data-testid="stAlert"] {border-radius:12px;} [data-testid="stPlotlyChart"],[data-testid="stDataFrame"] {background:#fff;border:1px solid #dce8e8;border-radius:16px;padding:.6rem;} section[data-testid="stSidebar"] [data-baseweb="input"] {background:#f7faf9;border:1px solid #d7e6e4;border-radius:10px;} button[data-testid="stBaseButton-secondary"] {border:1px solid #d3e5e2;border-radius:10px;color:#24565b;background:#f5faf9;} button[data-testid="stBaseButton-primary"] {border:0;border-radius:10px;background:#136e71;color:#fff;font-weight:700;} button:focus-visible {outline:3px solid #54bdb1;outline-offset:2px;} @media (max-width:700px) {[data-testid="stMainBlockContainer"] {padding-top:4.5rem;} .radar-hero {padding:1.6rem;} .hero-copy {max-width:none;} .radar-rings {display:none;} [data-testid="stMetric"] {padding:.85rem;}}</style><div class="radar-hero"><div class="hero-copy"><div class="hero-kicker">RESEARCH RADAR &nbsp; / &nbsp; OPENALEX + CROSSREF</div><h1>全球学术前沿<br>文献雷达</h1><p class="hero-intro">探索最新研究，查看领域分布与期刊影响力。</p><div class="hero-tags"><span>文献检索</span><span>摘要阅读</span><span>趋势洞察</span></div></div><div class="radar-rings" aria-hidden="true"></div></div>""", unsafe_allow_html=True)
st.caption("数据来自 OpenAlex（备用 Crossref），结果按发表日期排序，相关性请自行核验。IF 为内置参考值，未标注来源和年份，可能过时；未匹配不代表 IF 为零，请以官方来源为准。")
if 'search_input' not in st.session_state:
    st.session_state.search_input = "photocatalysis VOCs"

if 'search_history' not in st.session_state:
    st.session_state.search_history = ["machine learning catalyst", "photocatalysis VOCs", "glaucoma"]

def set_search_term(term):
    st.session_state.search_input = term

# ==========================================
# 2. 侧边栏：高级交互面板
# ==========================================
with st.sidebar:
    st.header("🕒 搜索历史")
    history_cols = st.columns(2)
    for i, term in enumerate(reversed(st.session_state.search_history[-6:])): 
        history_cols[i % 2].button(
            f"🔍 {term[:12]}..." if len(term)>12 else f"🔍 {term}", 
            key=f"hist_{i}", 
            help=term,
            on_click=set_search_term, 
            args=(term,)
        )
        
    st.markdown("---")
    st.header("⚙️ 检索参数设置")
    
    search_keyword = st.text_input("🔍 检索关键词", key="search_input")
    
    # 💡 核心改动 1：彻底分离日期选择，变成两个独立的输入框
    st.markdown("📅 **发表日期范围**")
    today = datetime.date.today()
    last_year = today - datetime.timedelta(days=365)
    
    col_d1, col_d2 = st.columns(2)
    with col_d1:
        start_date = st.date_input("起始日期", value=last_year, max_value=today)
    with col_d2:
        end_date = st.date_input("结束日期", value=today, max_value=today)

    max_papers = st.slider("📑 最大抓取数量 (拉得越多等得越久)", min_value=100, max_value=3000, value=1000, step=100)

# ==========================================
# 3. 史诗级全学科影响因子大字典 
# ==========================================
SUPER_IF_DICT = {
    "Nature": 64.8, "Science": 56.9, "Cell": 64.5, "Nature Communications": 16.6, "Science Advances": 13.6,
    "The New England Journal of Medicine": 158.5, "The Lancet": 168.9, "JAMA": 120.7, "BMJ": 105.7, 
    "Nature Medicine": 82.9, "Nature Biotechnology": 68.1,
    "Ophthalmology": 13.1, "JAMA Ophthalmology": 7.8, "Investigative Ophthalmology & Visual Science": 4.9,
    "PLoS One": 3.7, "Scientific Reports": 4.6, "Frontiers in Cell and Developmental Biology": 5.3, 
    "Frontiers in Immunology": 7.3, "International Journal of Molecular Sciences": 5.6, "Molecules": 4.6,
    "Medicine": 1.6, "BMC Public Health": 4.1, "BMC Medicine": 9.3,
    "Nature Machine Intelligence": 25.8, "IEEE Transactions on Pattern Analysis and Machine Intelligence": 23.6,
    "Expert Systems with Applications": 8.5, "Knowledge-Based Systems": 8.8,
    "Chemical Society Reviews": 46.2, "Advanced Materials": 29.4, "Journal of the American Chemical Society": 15.0, 
    "Energy & Environmental Science": 32.4, "Applied Catalysis B: Environment and Energy": 22.1, 
    "Chemical Engineering Journal": 15.1, "Water Research": 12.8, "Journal of Cleaner Production": 11.1, 
    "Science of The Total Environment": 9.8, "ACS Nano": 17.1, "Nano Letters": 10.8, "Small": 13.3
}
super_if_dict_lower = {k.lower(): v for k, v in SUPER_IF_DICT.items()}

# ==========================================
# 4. 核心抓取函数
# ==========================================
# 每次检索重新请求，避免缓存失败或不完整的结果
def decode_abstract(index): return " ".join(word for _, word in sorted((position, word) for word, positions in (index or {}).items() for position in positions))
@st.cache_data(ttl=86400, show_spinner=False)
def translate_abstract(abstract):
    translated = []
    for start in range(0, len(abstract), 2500):
        response = requests.get("https://translate.googleapis.com/translate_a/single", params={"client": "gtx", "sl": "auto", "tl": "zh-CN", "dt": "t", "q": abstract[start:start+2500]}, timeout=20)
        response.raise_for_status()
        translated.append("".join(piece[0] for piece in response.json()[0] if piece[0]))
    return "".join(translated)
def render_library(df):
    st.subheader("文献阅读")
    st.caption("摘要来自数据源 · 链接可能受出版商访问权限限制")
    months = df["发表日期"].astype(str).str[:7].value_counts().sort_index()
    fig = go.Figure(go.Bar(x=months.index, y=months.values, marker_color="#18a6a0"))
    fig.update_layout(title="发表趋势", height=230, margin=dict(l=20, r=20, t=45, b=20), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", yaxis_title="篇数")
    st.plotly_chart(fig, use_container_width=True)
    options = st.columns(2)
    only_abstract = options[0].checkbox("只看有摘要", key="only_abstract", on_change=lambda: st.session_state.update(reading_page=1))
    order = options[1].selectbox("阅读排序", ["发表日期（最新）", "被引次数（最高）"], key="reading_order", on_change=lambda: st.session_state.update(reading_page=1))
    df = df[df["摘要"].fillna("").astype(str).str.strip().ne("")] if only_abstract else df
    if order == "被引次数（最高）": df = df.assign(_cites=pd.to_numeric(df["被引"], errors="coerce").fillna(0)).sort_values("_cites", ascending=False, kind="stable")
    st.caption(f"阅读列表：{len(df)} 篇；筛选与排序不影响图表和全量导出。")
    if df.empty: st.info("没有符合条件的文献。"); return
    if st.session_state.get("reading_page", 1) > max(1, (len(df) + 9) // 10): st.session_state["reading_page"] = 1
    pages = max(1, (len(df) + 9) // 10)
    page = 1 if pages == 1 else st.number_input("页码", min_value=1, max_value=pages, value=1, step=1, key="reading_page")
    st.caption(f"第 {page} / {pages} 页 · 每页 10 篇")
    for i, row in df.iloc[(page-1)*10:page*10].iterrows():
        with st.container(border=True):
            st.markdown("#### " + str(row["标题"]))
            st.caption(f'{row["发表日期"]} · {row["期刊名"]} · 被引 {row["被引"]} 次')
            if row["作者"]: st.caption(row["作者"])
            link = row["原文链接"] or ""
            if link.startswith("https://"): st.link_button("打开原文 / 文献记录 ↗", link)
            with st.expander("查看摘要与中文翻译"):
                abstract = row["摘要"]
                if not abstract:
                    st.info("数据源未提供摘要。")
                else:
                    st.markdown("**原文摘要**")
                    st.write(abstract)
                    st.caption("点击翻译将摘要发送至 Google 翻译。机器翻译仅供参考。")
                    k = "translation_" + str(hash(abstract))
                    if st.button("翻译为中文", key="translate_button_" + str(i)):
                        try:
                            st.session_state[k] = translate_abstract(abstract)
                        except Exception:
                            st.warning("翻译暂不可用，请稍后重试。")
                    if k in st.session_state:
                        st.markdown("**中文摘要 · 机器翻译**")
                        st.write(st.session_state[k])
@st.cache_data(ttl=900, show_spinner=False)
def fetch_and_process_papers(keyword, start_str, end_str, limit):
    url = "https://api.openalex.org/works"
    papers_data = []
    page = 1
    
    while len(papers_data) < limit:
        params = {
            "search": keyword,
            "filter": f"from_publication_date:{start_str},to_publication_date:{end_str}",
            "sort": "publication_date:desc",
            "per-page": 200, 
            "page": page,
            "mailto": "academic_radar_user@gmail.com"
        }
        
        try:
            response = requests.get(url, params=params, timeout=15)
            if response.status_code != 200: st.warning(f"OpenAlex 请求失败（HTTP {response.status_code}），结果可能不完整。"); break
        except Exception:
            st.warning("OpenAlex 连接失败，结果可能不完整，请稍后重试。"); break
            
        data = response.json()
        results = data.get("results", [])
        if not results: break
            
        for item in results:
            source = (item.get("primary_location") or {}).get("source")
            journal = source.get("display_name", "Unknown") if source else "Unknown"
            
            concepts = item.get("concepts", [])
            sub_field = "Others"
            for c in concepts:
                if c.get("level", 0) > 0: 
                    sub_field = c.get("display_name", "Others")
                    break
            
            raw_doi_url = item.get("doi", "")
            clean_doi = raw_doi_url.replace("https://doi.org/", "") if raw_doi_url else ""
            
            papers_data.append({
                "发表日期": item.get("publication_date", ""),
                "标题": item.get("title", "No Title"),
                "期刊名": journal,
                "领域聚类": sub_field,
                "DOI": clean_doi,          
                "原文链接": raw_doi_url or (item.get("primary_location") or {}).get("landing_page_url") or item.get("id") or "", "摘要": decode_abstract(item.get("abstract_inverted_index")), "作者": ", ".join((a.get("author") or {}).get("display_name", "") for a in (item.get("authorships") or [])[:5]), "被引": item.get("cited_by_count") or 0
            })
            if len(papers_data) >= limit: break
            
        page += 1
        time.sleep(0.1) 
    if not papers_data:
        try:
            import html
            params = {"query.bibliographic": keyword, "filter": f"type:journal-article,from-pub-date:{start_str},until-pub-date:{end_str}", "select": "DOI,title,container-title,published,issued,abstract,author,URL,is-referenced-by-count", "rows": min(limit, 100), "sort": "score", "order": "desc"}
            response = requests.get("https://api.crossref.org/works", params=params, timeout=20)
            response.raise_for_status()
            for item in response.json().get("message", {}).get("items", []):
                parts = (item.get("published") or item.get("issued") or {}).get("date-parts", [[]])[0]
                date = "-".join(str(n).zfill(2) for n in parts)
                doi = item.get("DOI") or ""
                abstract = html.unescape(re.sub(r"<[^>]+>", " ", item.get("abstract") or "")).strip()
                authors = ", ".join(" ".join(filter(None, [a.get("given"), a.get("family")])) for a in (item.get("author") or [])[:5])
                papers_data.append({"发表日期": date, "标题": (item.get("title") or ["No Title"])[0], "期刊名": (item.get("container-title") or ["Unknown"])[0], "领域聚类": "Crossref 未提供", "DOI": doi, "原文链接": item.get("URL") or ("https://doi.org/" + doi if doi else ""), "摘要": abstract, "作者": authors, "被引": item.get("is-referenced-by-count") or 0})
            papers_data.sort(key=lambda row: row["发表日期"], reverse=True); st.info("OpenAlex 无结果或不可用；已查询 Crossref（仅期刊文章，按相关度选取最多 100 条并按日期展示；未提供领域分类）。")
        except Exception:
            st.warning("Crossref 暂不可用，请稍后重试。")
            
    df = pd.DataFrame(papers_data)
    if not df.empty:
        def match_if(journal_name):
            j_lower = str(journal_name).lower()
            if j_lower in super_if_dict_lower: return super_if_dict_lower[j_lower]
            for key, val in super_if_dict_lower.items():
                if key == j_lower: return val
            return None
        df['IF'] = df['期刊名'].apply(match_if)
    return df

# ==========================================
# 5. 主程序渲染
# ==========================================
if st.sidebar.button("🚀 开始深度检索", type="primary", use_container_width=True):
    st.session_state["radar_params"] = (search_keyword, start_date, end_date, max_papers)
    st.session_state.pop("reading_page", None)
    fetch_and_process_papers.clear()
if "radar_params" in st.session_state:
    search_keyword, start_date, end_date, max_papers = st.session_state["radar_params"]
    
    
    if search_keyword and search_keyword not in st.session_state.search_history:
        st.session_state.search_history.append(search_keyword)
    
    # 确保起始日期不晚于结束日期
    if start_date > end_date:
        st.error("⚠️ 起始日期不能晚于结束日期，请重新选择！")
    else:
        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")
        
        with st.spinner(f"正在全速抓取 {start_str} 至 {end_str} 期间的大数据，可能需要十几秒，请耐心等待..."):
            df = fetch_and_process_papers(search_keyword, start_str, end_str, max_papers)
        
        if df.empty:
            st.error("未获取到文献。若上方有请求失败提示，请稍后重试；否则可放宽日期范围或更换关键词。")
        else:
            st.success(f"🎉 抓取成功！共获取 {len(df)} 篇文献。")
            
            df_with_if = df.dropna(subset=['IF']).copy()
            match_rate = len(df_with_if) / len(df) * 100 if len(df) > 0 else 0
            
            col1, col2, col3 = st.columns(3)
            col1.metric("抓取总文献数", f"{len(df)} 篇")
            col2.metric("成功匹配 IF 数量", f"{len(df_with_if)} 篇")
            col3.metric("IF 匹配率", f"{match_rate:.1f}%")

            render_library(df)
            if not df_with_if.empty:
                st.subheader("📊 领域热度与质量双轴图")
                
                # 统计发文量并降序排列
                count_df = df_with_if['领域聚类'].value_counts().reset_index()
                count_df.columns = ['领域聚类', '发文量']
                
                # 💡 核心改动 2：智能限制图表的 X 轴分类数量，避免拥挤
                TOP_N = 15
                if len(count_df) > TOP_N:
                    st.info(f"💡 检测到细分领域多达 {len(count_df)} 个。为了保持图表清晰，上方双轴图仅展示发文量排名前 {TOP_N} 的核心领域。下方表格包含所有完整数据。")
                    top_fields = count_df.head(TOP_N)['领域聚类'].tolist()
                    df_plot = df_with_if[df_with_if['领域聚类'].isin(top_fields)].copy()
                    count_df_plot = count_df.head(TOP_N)
                else:
                    df_plot = df_with_if.copy()
                    count_df_plot = count_df.copy()
                
                fig = make_subplots(specs=[[{"secondary_y": True}]])
                
                # 画柱状图 (基于 Top N)
                fig.add_trace(
                    go.Bar(
                        x=count_df_plot['领域聚类'], y=count_df_plot['发文量'], name="发文数量 (右轴)",
                        marker_color='rgba(135, 206, 250, 0.4)',
                        hovertemplate="<b>领域</b>: %{x}<br><b>发文量</b>: %{y} 篇<extra></extra>"
                    ), secondary_y=True,
                )
                
                # 画散点图 (基于 Top N)
                for field in count_df_plot['领域聚类']:
                    df_sub = df_plot[df_plot['领域聚类'] == field]
                    hover_text = (
                        "<b>影响因子:</b> " + df_sub['IF'].astype(str) + "<br>" +
                        "<b>标题:</b> " + df_sub['标题'].str[:80] + "...<br>" +
                        "<b>期刊:</b> " + df_sub['期刊名'] + "<br>" +
                        "<b>DOI:</b> " + df_sub['DOI']
                    )
                    
                    fig.add_trace(
                        go.Box(
                            y=df_sub['IF'], x=df_sub['领域聚类'], name="影响因子 (左轴)",
                            boxpoints='all', jitter=0.5, pointpos=0,
                            fillcolor='rgba(0,0,0,0)', line=dict(color='rgba(0,0,0,0)'),
                            marker=dict(size=7, color='#ff7f0e', opacity=0.8, line=dict(width=1, color='white')),
                            text=hover_text, hoverinfo='text', showlegend=False
                        ), secondary_y=False,
                    )
                    
                fig.update_layout(
                    xaxis_tickangle=-35, height=650, plot_bgcolor='rgba(250,250,250,1)', hovermode="closest",
                    barmode='overlay', legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                
                fig.update_yaxes(title_text="<b>影响因子 (IF)</b> [橙色散点]", secondary_y=False, gridcolor='rgba(200,200,200,0.3)')
                fig.update_yaxes(title_text="<b>发文数量 (篇)</b> [蓝色柱状图]", secondary_y=True, showgrid=False)
                
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.warning("⚠️ 未能匹配到影响因子。您可以查阅下方完整列表。")

            st.subheader("📋 详细文献全量数据 (可滚动查看全部)")
            df_display = df.copy()
            df_display['IF'] = df_display['IF'].fillna("未匹配")
            export_cols = ["发表日期", "标题", "作者", "期刊名", "DOI", "原文链接", "领域聚类", "IF", "被引"]
            export_df = df_display.reindex(columns=export_cols).copy()
            export_df = export_df.apply(lambda col: col.map(lambda v: "'" + v if isinstance(v, str) and (v.lstrip().startswith(("=", "+", "-", "@")) or v.lstrip(" ").startswith(("\t", "\r", "\n"))) else v))
            st.download_button("下载检索结果 CSV", export_df.to_csv(index=False).encode("utf-8-sig"), file_name="literature-results.csv", mime="text/csv")
            st.caption("仅导出本次检索返回的元数据，不代表数据库全部结果。")
            
            # 💡 核心改动 3：大幅增加表格高度 (height=800)，实现“巨幅展示”
            st.dataframe(
                df_display[['发表日期', '领域聚类', 'IF', '期刊名', '标题', 'DOI', '原文链接']],
                use_container_width=True,
                height=800,  # 让表格框变得非常高
                hide_index=True,
                column_config={
                    "原文链接": st.column_config.LinkColumn(
                        "原文链接",
                        help="点击直接前往论文原始页面",
                        display_text="点击访问 🌐" 
                    )
                }
            )

else: st.markdown("""<style>.guide {margin-top:1.3rem;padding:2rem;border:1px solid #dce8e8;border-radius:20px;background:#fff;box-shadow:0 8px 28px rgba(22,63,70,.06);} .guide-kicker {color:#147d7c;font-size:.75rem;font-weight:800;letter-spacing:.12em;} .guide h3 {color:#173c4b;font-size:1.5rem;margin:.5rem 0;padding:0;} .guide p {color:#526f76;line-height:1.55;margin:.4rem 0 1.3rem;} .guide-steps {display:flex;flex-wrap:wrap;gap:.75rem;} .guide-step {flex:1 1 11rem;min-width:0;padding:1rem 1.1rem;border:1px solid #e0efec;border-radius:14px;background:#f5faf9;} .guide-step b {display:block;color:#13807c;font-size:.8rem;letter-spacing:.08em;} .guide-step strong {display:block;color:#173c4b;font-size:1rem;margin:.35rem 0;} .guide-step small {color:#5c767b;font-size:.82rem;line-height:1.4;} </style><div class="guide"><div class="guide-kicker">开始探索 &nbsp; / &nbsp; GET STARTED</div><h3>发现与你相关的研究</h3><p>在左侧设置检索条件，即可查看文献、领域分布和期刊影响力。</p><div class="guide-steps"><div class="guide-step"><b>01</b><strong>输入关键词</strong><small>填写感兴趣的研究主题</small></div><div class="guide-step"><b>02</b><strong>设定日期</strong><small>选择关注的发表范围</small></div><div class="guide-step"><b>03</b><strong>开始检索</strong><small>查看文献与趋势</small></div></div></div>""", unsafe_allow_html=True)
