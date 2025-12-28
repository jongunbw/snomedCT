"""
TOF-MRA 논문 네트워크 분석 도구 - Streamlit GUI
여러 논문을 통합 처리하여 네트워크 구축
"""

import streamlit as st
import pandas as pd
import json
import os
from datetime import datetime
from paper_network_builder import PaperNetworkBuilder
import time

# 페이지 설정
st.set_page_config(
    page_title="TOF-MRA 논문 분석",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 세션 스테이트 초기화
if 'papers_data' not in st.session_state:
    st.session_state.papers_data = None
if 'network_builder' not in st.session_state:
    st.session_state.network_builder = None
if 'analysis_done' not in st.session_state:
    st.session_state.analysis_done = False
if 'paper_notes' not in st.session_state:
    st.session_state.paper_notes = {}

# 타이틀
st.title("📚 TOF-MRA 논문 네트워크 분석 도구")
st.markdown("---")

# ============ 사이드바: 설정 및 입력 ============
with st.sidebar:
    st.header("⚙️ 설정")
    
    # DOI 입력
    st.subheader("1️⃣ 논문 DOI 입력")
    st.caption("여러 논문을 분석하려면 한 줄에 하나씩 입력하세요")
    
    doi_input = st.text_area(
        "DOI 목록",
        height=150,
        placeholder="예시:\n10.3389/frai.2020.552258\n10.3389/fnins.2020.592352\n10.3389/fnins.2019.00097",
        help="한 줄에 하나씩 DOI를 입력하세요"
    )
    
    # DOI 파싱
    dois = [doi.strip() for doi in doi_input.split('\n') if doi.strip()]
    
    if dois:
        st.success(f"✓ {len(dois)}개의 논문 입력됨")
        with st.expander("입력된 논문 보기"):
            for i, doi in enumerate(dois, 1):
                st.text(f"{i}. {doi}")
    
    st.markdown("---")
    
    # Depth 설정
    st.subheader("2️⃣ 탐색 깊이 설정")
    
    depth1_limit = st.number_input(
        "Depth 1 (1차 references)",
        min_value=1,
        max_value=50,
        value=10,
        help="각 기준 논문의 상위 N개 references"
    )
    
    depth2_limit = st.number_input(
        "Depth 2 (2차 references)",
        min_value=1,
        max_value=20,
        value=5,
        help="각 Depth 1 논문의 상위 N개 references"
    )
    
    st.markdown("---")
    
    # 출력 디렉토리
    st.subheader("3️⃣ 출력 디렉토리")
    output_dir = st.text_input(
        "저장 경로",
        value="./output",
        help="결과 파일이 저장될 폴더"
    )
    
    st.markdown("---")
    
    # 분석 시작 버튼
    analyze_button = st.button(
        "🚀 분석 시작",
        type="primary",
        use_container_width=True,
        disabled=len(dois) == 0
    )

# ============ 메인 영역 ============

# 분석 시작
if analyze_button:
    st.session_state.analysis_done = False
    st.session_state.papers_data = None
    
    # 출력 디렉토리 생성
    os.makedirs(output_dir, exist_ok=True)
    
    # 진행 상황 표시
    st.header("🔄 분석 진행 중...")
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # 네트워크 빌더 초기화
    builder = PaperNetworkBuilder()
    
    try:
        # 전체 진행 단계
        total_steps = len(dois) + 2  # DOI 수집 + Depth1 + Depth2
        current_step = 0
        
        # 각 DOI에 대해 기준 논문 수집
        status_text.text("📖 기준 논문 수집 중...")
        all_seed_papers = []
        
        for i, doi in enumerate(dois):
            status_text.text(f"📖 논문 {i+1}/{len(dois)} 수집 중: {doi[:50]}...")
            paper = builder.get_paper_from_semantic_scholar(doi, 'DOI')
            
            if paper:
                info = builder.extract_paper_info(paper, depth=0)
                builder.papers[info['paper_id']] = info
                all_seed_papers.append((info['paper_id'], paper))
                st.success(f"✓ {info['title'][:60]}...")
            else:
                st.error(f"✗ 논문을 찾을 수 없습니다: {doi}")
            
            current_step += 1
            progress_bar.progress(current_step / total_steps)
            time.sleep(1)  # API rate limit
        
        if not all_seed_papers:
            st.error("❌ 수집된 논문이 없습니다. DOI를 확인해주세요.")
            st.stop()
        
        # Depth 1: 모든 기준 논문의 references 통합
        status_text.text(f"🔍 Depth 1: 1차 references 수집 중 (최대 {depth1_limit}개)...")
        
        all_depth1_refs = []
        for seed_id, seed_paper in all_seed_papers:
            time.sleep(1)
            refs = builder.get_references(seed_id, limit=50)
            
            for ref in refs:
                if ref:
                    info = builder.extract_paper_info(ref, depth=1, parent_id=seed_id)
                    if info:
                        all_depth1_refs.append(info)
        
        # Relevance score로 정렬하여 상위 N개 선택
        all_depth1_refs.sort(key=lambda x: x['relevance_score'], reverse=True)
        
        # 중복 제거 (이미 있는 논문 제외)
        unique_depth1 = []
        seen_ids = set(builder.papers.keys())
        
        for info in all_depth1_refs:
            if info['paper_id'] not in seen_ids and len(unique_depth1) < depth1_limit * len(dois):
                unique_depth1.append(info)
                seen_ids.add(info['paper_id'])
        
        # 실제로는 depth1_limit * 논문수 만큼 선택 (하지만 최대치)
        selected_depth1 = unique_depth1[:depth1_limit * len(dois)]
        
        for info in selected_depth1:
            builder.papers[info['paper_id']] = info
            # 각 seed paper와 연결
            for seed_id, _ in all_seed_papers:
                builder.edges.append({
                    'source': seed_id,
                    'target': info['paper_id'],
                    'depth': 1
                })
        
        st.success(f"✓ {len(selected_depth1)}개의 1차 references 선택")
        
        current_step += 1
        progress_bar.progress(current_step / total_steps)
        
        # Depth 2: 각 Depth 1 논문의 references
        status_text.text(f"🔍 Depth 2: 2차 references 수집 중...")
        
        depth2_count = 0
        for i, info in enumerate(selected_depth1):
            paper_id = info['paper_id']
            
            time.sleep(1)
            refs = builder.get_references(paper_id, limit=30)
            
            depth2_candidates = []
            for ref in refs:
                if ref:
                    ref_id = ref.get('paperId', '')
                    if ref_id and ref_id not in builder.papers:
                        ref_info = builder.extract_paper_info(ref, depth=2, parent_id=paper_id)
                        if ref_info:
                            depth2_candidates.append(ref_info)
            
            depth2_candidates.sort(key=lambda x: x['relevance_score'], reverse=True)
            depth2_selected = depth2_candidates[:depth2_limit]
            
            for ref_info in depth2_selected:
                ref_id = ref_info['paper_id']
                builder.papers[ref_id] = ref_info
                builder.edges.append({
                    'source': paper_id,
                    'target': ref_id,
                    'depth': 2
                })
                depth2_count += 1
            
            if (i + 1) % 5 == 0:
                status_text.text(f"🔍 Depth 2: {i+1}/{len(selected_depth1)} 처리 완료... (총 {depth2_count}개)")
        
        st.success(f"✓ {depth2_count}개의 2차 references 수집")
        
        current_step += 1
        progress_bar.progress(1.0)
        
        # 완료
        status_text.text("✅ 분석 완료!")
        st.balloons()
        
        # 결과 저장
        st.session_state.network_builder = builder
        st.session_state.papers_data = pd.DataFrame(builder.papers.values())
        st.session_state.analysis_done = True
        
        # 파일 자동 저장
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        excel_file = os.path.join(output_dir, f"TOF_MRA_Literature_Map_{timestamp}.xlsx")
        json_file = os.path.join(output_dir, f"paper_network_{timestamp}.json")
        
        builder.export_to_excel(excel_file)
        builder.save_json(json_file)
        
        st.success(f"📁 파일 저장 완료: {output_dir}")
        
    except Exception as e:
        st.error(f"❌ 오류 발생: {str(e)}")
        import traceback
        st.code(traceback.format_exc())

# ============ 결과 표시 ============
if st.session_state.analysis_done and st.session_state.papers_data is not None:
    
    st.markdown("---")
    st.header("📊 분석 결과")
    
    df = st.session_state.papers_data
    
    # 통계 요약
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("총 논문 수", len(df))
    with col2:
        st.metric("Depth 0 (기준)", len(df[df['depth'] == 0]))
    with col3:
        st.metric("Depth 1", len(df[df['depth'] == 1]))
    with col4:
        st.metric("Depth 2", len(df[df['depth'] == 2]))
    
    st.markdown("---")
    
    # 필터링 옵션
    st.subheader("🔍 필터 및 검색")
    
    filter_col1, filter_col2, filter_col3 = st.columns(3)
    
    with filter_col1:
        depth_filter = st.multiselect(
            "Depth",
            options=[0, 1, 2],
            default=[0, 1, 2]
        )
    
    with filter_col2:
        min_year = int(df['year'].min()) if df['year'].dtype != 'object' else 2000
        max_year = int(df['year'].max()) if df['year'].dtype != 'object' else 2025
        year_range = st.slider(
            "연도 범위",
            min_value=min_year,
            max_value=max_year,
            value=(min_year, max_year)
        )
    
    with filter_col3:
        min_relevance = st.slider(
            "최소 Relevance Score",
            min_value=0.0,
            max_value=1.0,
            value=0.0,
            step=0.1
        )
    
    # 검색
    search_query = st.text_input("🔎 제목/저자 검색", "")
    
    # 필터 적용
    filtered_df = df[df['depth'].isin(depth_filter)]
    
    if df['year'].dtype != 'object':
        filtered_df = filtered_df[
            (filtered_df['year'] >= year_range[0]) & 
            (filtered_df['year'] <= year_range[1])
        ]
    
    filtered_df = filtered_df[filtered_df['relevance_score'] >= min_relevance]
    
    if search_query:
        filtered_df = filtered_df[
            filtered_df['title'].str.contains(search_query, case=False, na=False) |
            filtered_df['authors'].str.contains(search_query, case=False, na=False)
        ]
    
    st.info(f"📄 {len(filtered_df)}개 논문 표시 중 (전체 {len(df)}개)")
    
    # 정렬 옵션
    sort_col1, sort_col2 = st.columns([3, 1])
    with sort_col1:
        sort_by = st.selectbox(
            "정렬 기준",
            options=['relevance_score', 'citations', 'year', 'title'],
            format_func=lambda x: {
                'relevance_score': 'Relevance Score',
                'citations': '인용수',
                'year': '연도',
                'title': '제목'
            }[x]
        )
    with sort_col2:
        sort_order = st.selectbox("순서", options=['내림차순', '오름차순'])
    
    # 정렬 적용
    filtered_df = filtered_df.sort_values(
        by=sort_by,
        ascending=(sort_order == '오름차순')
    )
    
    st.markdown("---")
    
    # 테이블 표시
    st.subheader("📋 논문 목록")
    
    # 컬럼 설정
    display_df = filtered_df[['depth', 'title', 'authors', 'year', 'journal', 
                               'citations', 'relevance_score', 'doi', 'url']].copy()
    
    # PDF 링크 생성 (DOI 기반)
    display_df['pdf_link'] = display_df['doi'].apply(
        lambda x: f"https://sci-hub.se/{x}" if x else ""
    )
    
    # Dataframe 표시 (인터랙티브)
    st.dataframe(
        display_df,
        column_config={
            "depth": st.column_config.NumberColumn("Depth", width="small"),
            "title": st.column_config.TextColumn("제목", width="large"),
            "authors": st.column_config.TextColumn("저자", width="medium"),
            "year": st.column_config.NumberColumn("연도", width="small"),
            "journal": st.column_config.TextColumn("저널", width="medium"),
            "citations": st.column_config.NumberColumn("인용수", width="small"),
            "relevance_score": st.column_config.ProgressColumn(
                "Relevance",
                min_value=0,
                max_value=1,
                format="%.2f"
            ),
            "doi": st.column_config.TextColumn("DOI", width="medium"),
            "url": st.column_config.LinkColumn("Semantic Scholar", width="small"),
            "pdf_link": st.column_config.LinkColumn("PDF (Sci-Hub)", width="small"),
        },
        hide_index=True,
        use_container_width=True,
        height=600
    )
    
    # 선택된 논문 상세보기
    st.markdown("---")
    st.subheader("📖 논문 상세보기")
    
    paper_titles = filtered_df['title'].tolist()
    selected_title = st.selectbox("논문 선택", options=paper_titles, index=0)
    
    if selected_title:
        selected_paper = filtered_df[filtered_df['title'] == selected_title].iloc[0]
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown(f"### {selected_paper['title']}")
            st.markdown(f"**저자:** {selected_paper['authors']}")
            st.markdown(f"**연도:** {selected_paper['year']} | **저널:** {selected_paper['journal']}")
            st.markdown(f"**인용수:** {selected_paper['citations']} | **Relevance:** {selected_paper['relevance_score']:.3f}")
            
            if selected_paper['abstract']:
                st.markdown("**초록:**")
                st.write(selected_paper['abstract'])
        
        with col2:
            st.markdown("**링크:**")
            if selected_paper['doi']:
                st.markdown(f"🔗 [DOI](https://doi.org/{selected_paper['doi']})")
                st.markdown(f"📄 [PDF (Sci-Hub)](https://sci-hub.se/{selected_paper['doi']})")
            st.markdown(f"🔬 [Semantic Scholar]({selected_paper['url']})")
            
            # 메모 기능
            st.markdown("**메모:**")
            paper_id = selected_paper['paper_id']
            
            current_note = st.session_state.paper_notes.get(paper_id, "")
            note = st.text_area(
                "메모 작성",
                value=current_note,
                height=150,
                key=f"note_{paper_id}"
            )
            
            if st.button("💾 메모 저장"):
                st.session_state.paper_notes[paper_id] = note
                st.success("메모가 저장되었습니다!")
    
    # 다운로드 섹션
    st.markdown("---")
    st.subheader("📥 결과 다운로드")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # 필터링된 데이터를 CSV로
        csv = filtered_df.to_csv(index=False).encode('utf-8-sig')
        st.download_button(
            label="📊 CSV 다운로드",
            data=csv,
            file_name=f"papers_filtered_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv"
        )
    
    with col2:
        # JSON 다운로드
        if st.session_state.network_builder:
            json_data = {
                'papers': st.session_state.network_builder.papers,
                'edges': st.session_state.network_builder.edges,
                'notes': st.session_state.paper_notes
            }
            json_str = json.dumps(json_data, indent=2, ensure_ascii=False)
            st.download_button(
                label="📄 JSON 다운로드",
                data=json_str,
                file_name=f"paper_network_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json"
            )
    
    with col3:
        st.info("💡 엑셀 파일은 output 폴더에 자동 저장됩니다")

else:
    # 초기 화면
    st.info("👈 왼쪽 사이드바에서 DOI를 입력하고 '분석 시작' 버튼을 클릭하세요.")
    
    st.markdown("### 📖 사용 방법")
    st.markdown("""
    1. **사이드바에서 DOI 입력**: 분석하고 싶은 논문의 DOI를 한 줄에 하나씩 입력
    2. **설정 조정**: Depth 1/2 limit, 출력 디렉토리 설정
    3. **분석 시작**: 버튼 클릭하면 자동으로 논문 네트워크 구축
    4. **결과 확인**: 테이블에서 필터링, 정렬, 검색 가능
    5. **상세보기**: 논문 선택하면 초록, PDF 링크, 메모 작성 가능
    6. **다운로드**: CSV, JSON으로 결과 저장
    """)
    
    st.markdown("### 💡 예시 DOI")
    st.code("""10.3389/frai.2020.552258
10.3389/fnins.2020.592352
10.3389/fnins.2019.00097""")
    
    st.markdown("### ⚙️ 기본 설정")
    st.markdown("""
    - **Depth 1 Limit**: 10 (각 논문의 상위 10개 references)
    - **Depth 2 Limit**: 5 (각 Depth 1 논문의 상위 5개 references)
    - **예상 소요 시간**: 논문 3개 기준 약 20-30분
    """)
