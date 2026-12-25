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
st.markdown("""<style>.stApp{background:#f1f7f6;color:#173447} [data-testid="stMainBlockContainer"]{max-width:1200px;padding-top:3rem} [data-testid="stSidebar"]{background:#fff} div.stButton>button{border-radius:10px} </style>""", unsafe_allow_html=True)

if 'search_input' not in st.session_state:
    st.session_state.search_input = "photocatalysis VOCs"

if 'search_history' not in st.session_state: st.session_state.search_history = [("主题关键词", "machine learning catalyst"), ("主题关键词", "photocatalysis VOCs"), ("主题关键词", "glaucoma")]
st.session_state.search_history = [h if isinstance(h, tuple) else ("DOI" if h.lower().startswith(("10.", "https://doi.org/")) else "主题关键词", h) for h in st.session_state.search_history]
def set_search_term(mode, term): st.session_state.search_input = term; st.session_state.search_mode = mode
    
# ==========================================
# 2. 侧边栏：高级交互面板
# ==========================================
with st.sidebar:
    st.header("🕒 搜索历史")
    history_cols = st.columns(2)
    for i, (mode, term) in enumerate(reversed(st.session_state.search_history[-6:])):
        history_cols[i % 2].button(
            f"{mode}: {term[:12]}..." if len(term) > 12 else f"{mode}: {term}",
            key=f"hist_{i}", 
            help=term,
            on_click=set_search_term, 
            args=(mode, term),
        )
        
    st.markdown("---")
    st.header("⚙️ 检索参数设置")
    
    
    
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
st.markdown("""<div style="background:linear-gradient(120deg,#102f42,#087d7b);border-radius:22px;padding:2rem;color:white;margin:0 0 1.3rem"><div style="font-size:.75rem;letter-spacing:.16em;color:#9fe8db">RESEARCH RADAR · OPEN ALEX / CROSSREF</div><h1 style="color:white;margin:.5rem 0">从一个问题，发现相关研究</h1><p style="color:#d5eeeb;margin:0">检索文献、阅读摘要、观察趋势并导出结果</p></div>""", unsafe_allow_html=True); search_cols = st.columns([2, 5]); search_mode = search_cols[0].selectbox("搜索方式", ["主题关键词", "文章标题", "作者", "期刊", "DOI"], key="search_mode"); search_keyword = search_cols[1].text_input("输入检索内容", key="search_input", placeholder="输入主题、标题、作者、期刊或 DOI"); search_clicked = st.button("开始检索", type="primary", use_container_width=True); st.caption("在左侧调整日期和数量。标题、作者、期刊为 Crossref 相关性检索，不保证精确匹配；DOI 精确查找并忽略日期。"); st.caption("数据来自 OpenAlex 或 Crossref，覆盖可能不完整。IF 为未标注来源和年份的内置参考值，可能过时；未匹配不代表为零，请以官方来源为准。")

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
    fig.update_xaxes(type="category")
    st.plotly_chart(fig, use_container_width=True)
    options = st.columns(2)
    local_term = st.text_input("在阅读列表中筛选标题、作者或期刊", key="reading_filter", on_change=lambda: st.session_state.update(reading_page=1)); df = df[df[["标题", "作者", "期刊名"]].fillna("").astype(str).apply(lambda col: col.str.contains(local_term.strip(), case=False, regex=False)).any(axis=1)] if local_term.strip() else df; st.caption("此筛选仅影响阅读列表，不改变图表或 CSV。")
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
@st.cache_data(ttl=86400, show_spinner=False)
def translate_query(query):
    response = requests.get("https://translate.googleapis.com/translate_a/single", params={"client": "gtx", "sl": "auto", "tl": "en", "dt": "t", "q": query}, timeout=20)
    response.raise_for_status()
    result = "".join(piece[0] for piece in response.json()[0] if piece[0]).strip()
    if not result or result == query: raise ValueError("Translation unavailable")
    return result
def resolve_query(query, mode):
    query = query.strip()
    if mode != "主题关键词" or not re.search(r"[\u3400-\u9fff\uf900-\ufaff]", query): return query
    try:
        translated = translate_query(query)
    except Exception:
        st.error("中文关键词翻译不可用，请稍后重试或输入英文关键词。")
        st.stop()
    st.info("英文检索词（Google 机器翻译，仅供参考）: " + translated)
    return translated
@st.cache_data(ttl=900, show_spinner=False)
def fetch_and_process_papers(keyword, start_str, end_str, limit, mode="主题关键词"):
    url = "https://api.openalex.org/works"
    papers_data = []
    page = 1
    
    while mode == "主题关键词" and len(papers_data) < limit:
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
            import html; from urllib.parse import quote
            params = {"query.bibliographic": keyword, "filter": f"type:journal-article,from-pub-date:{start_str},until-pub-date:{end_str}", "select": "DOI,title,container-title,published,issued,abstract,author,URL,is-referenced-by-count", "rows": min(limit, 100), "sort": "score", "order": "desc"}
            params[{"文章标题": "query.title", "作者": "query.author", "期刊": "query.container-title"}.get(mode, "query.bibliographic")] = params.pop("query.bibliographic")
            response = requests.get("https://api.crossref.org/works/" + quote(re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", keyword.strip(), flags=re.I), safe="/") if mode == "DOI" else "https://api.crossref.org/works", params=None if mode == "DOI" else params, timeout=20)
            response.raise_for_status()
            for item in ([response.json().get("message", {})] if mode == "DOI" else response.json().get("message", {}).get("items", [])):
                parts = (item.get("published") or item.get("issued") or {}).get("date-parts", [[]])[0]
                date = "-".join(str(n).zfill(2) for n in parts)
                doi = item.get("DOI") or ""
                abstract = html.unescape(re.sub(r"<[^>]+>", " ", item.get("abstract") or "")).strip()
                authors = ", ".join(" ".join(filter(None, [a.get("given"), a.get("family")])) for a in (item.get("author") or [])[:5])
                papers_data.append({"发表日期": date, "标题": (item.get("title") or ["No Title"])[0], "期刊名": (item.get("container-title") or ["Unknown"])[0], "领域聚类": "Crossref 未提供", "DOI": doi, "原文链接": item.get("URL") or ("https://doi.org/" + doi if doi else ""), "摘要": abstract, "作者": authors, "被引": item.get("is-referenced-by-count") or 0})
            papers_data.sort(key=lambda row: row["发表日期"], reverse=True); st.info("数据来自 Crossref。DOI 为精确查找；其他方式限期刊文章，先按相关性选取最多 100 条再按日期展示，元数据可能不完整。")
        except Exception:
            st.warning("Crossref 查询失败或未找到 DOI，请检查输入或稍后重试。")
            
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
st.caption("主题关键词支持中文，检索时通过 Google 翻译成英文。译文仅供参考，也可直接输入英文。")
if search_clicked:
    st.session_state["radar_params"] = (search_keyword, start_date, end_date, max_papers); st.session_state["radar_mode"] = search_mode
    st.session_state.pop("reading_page", None); st.session_state.pop("reading_filter", None)
    fetch_and_process_papers.clear()
if "radar_params" in st.session_state:
    search_keyword, start_date, end_date, max_papers = st.session_state["radar_params"]
    
    
    if search_keyword and (st.session_state.get("radar_mode", "主题关键词"), search_keyword) not in st.session_state.search_history:
        st.session_state.search_history.append((st.session_state.get("radar_mode", "主题关键词"), search_keyword))
    
    # 确保起始日期不晚于结束日期
    if not search_keyword.strip() or (start_date > end_date and st.session_state.get("radar_mode") != "DOI"):
        st.error("请输入检索内容，并检查日期范围。")
    else:
        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")
        
        with st.spinner(f"正在全速抓取 {start_str} 至 {end_str} 期间的大数据，可能需要十几秒，请耐心等待..."):
            df = fetch_and_process_papers(resolve_query(search_keyword, st.session_state.get("radar_mode", "主题关键词")), start_str, end_str, max_papers, st.session_state.get("radar_mode", "主题关键词"))
        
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

else: st.markdown("""<div style="background:white;border:1px solid #dce8e7;border-radius:20px;padding:1.5rem;margin-top:1rem"><div style="font-size:.75rem;letter-spacing:.12em;color:#087d7b">YOUR RESEARCH WORKSPACE</div><h3 style="margin:.4rem 0">从检索到阅读</h3><p style="color:#536b72">选择搜索方式，输入内容，再在左侧设定时间范围。</p><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px"><div style="background:#f1f7f6;padding:1rem;border-radius:12px"><b>01 · 发现</b><p>主题、标题、作者、期刊或 DOI</p></div><div style="background:#f1f7f6;padding:1rem;border-radius:12px"><b>02 · 阅读</b><p>查看摘要、翻译和原文链接</p></div><div style="background:#f1f7f6;padding:1rem;border-radius:12px"><b>03 · 整理</b><p>筛选、排序、观察趋势与导出 CSV</p></div></div><p style="color:#647b80;font-size:.85rem;margin-top:1rem">数据覆盖和摘要取决于来源；检索历史仅保存在当前会话。</p></div>""", unsafe_allow_html=True)
