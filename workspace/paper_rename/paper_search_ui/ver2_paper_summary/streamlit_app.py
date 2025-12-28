"""
TOF-MRA 논문 네트워크 분석 도구 - Streamlit GUI
여러 논문을 통합 처리하여 네트워크 구축
"""

import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import json
import os
from datetime import datetime
from paper_network_builder import PaperNetworkBuilder
from visualizer import PaperNetworkVisualizer
import time
import requests

# 논문 검색 함수
def search_papers(query: str, limit: int = 10, retry_count: int = 3):
    """Semantic Scholar API로 논문 검색 (재시도 및 캐싱 포함)"""
    
    # 캐시 확인
    cache_key = f"{query}_{limit}"
    if 'search_cache' not in st.session_state:
        st.session_state.search_cache = {}
    
    if cache_key in st.session_state.search_cache:
        return st.session_state.search_cache[cache_key], None
    
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        'query': query,
        'limit': limit,
        'fields': 'paperId,title,authors,year,citationCount,abstract,externalIds,venue'
    }
    
    for attempt in range(retry_count):
        try:
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                papers = data.get('data', [])
                # 캐시에 저장
                st.session_state.search_cache[cache_key] = papers
                return papers, None  # 성공
            elif response.status_code == 429:
                # Rate limit - 재시도
                if attempt < retry_count - 1:
                    wait_time = (attempt + 1) * 2  # 2, 4, 6초
                    time.sleep(wait_time)
                    continue
                else:
                    return [], "API 요청 제한 초과 (429). 1-2분 후 다시 시도해주세요."
            else:
                error_msg = f"API 오류 (상태 코드: {response.status_code})"
                try:
                    error_data = response.json()
                    if 'error' in error_data:
                        error_msg += f" - {error_data['error']}"
                except:
                    pass
                return [], error_msg
        except requests.exceptions.Timeout:
            if attempt < retry_count - 1:
                time.sleep(2)
                continue
            return [], "요청 시간 초과 (15초). 인터넷 연결을 확인하세요."
        except requests.exceptions.ConnectionError:
            return [], "네트워크 연결 오류. 인터넷 연결을 확인하세요."
        except Exception as e:
            return [], f"오류 발생: {str(e)}"
    
    return [], "알 수 없는 오류"

# 논문 요약 함수 (Hugging Face)
def summarize_abstract(text: str, model: str = "facebook/bart-large-cnn"):
    """
    Hugging Face Inference API를 사용하여 논문 초록 요약
    무료 API 사용 (API key 불필요)
    """
    # 캐시 확인
    cache_key = f"summary_{hash(text)}"
    if 'summary_cache' not in st.session_state:
        st.session_state.summary_cache = {}
    
    if cache_key in st.session_state.summary_cache:
        return st.session_state.summary_cache[cache_key], None
    
    # 너무 짧은 텍스트는 요약 불필요
    if len(text.split()) < 50:
        return text, None
    
    # Hugging Face Inference API
    API_URL = f"https://api-inference.huggingface.co/models/{model}"
    
    # 텍스트 길이 제한 (모델마다 다름, BART는 1024 토큰)
    max_length = 800  # 단어 기준
    if len(text.split()) > max_length:
        text = ' '.join(text.split()[:max_length]) + "..."
    
    payload = {
        "inputs": text,
        "parameters": {
            "max_length": 150,  # 요약 최대 길이
            "min_length": 50,   # 요약 최소 길이
            "do_sample": False
        }
    }
    
    try:
        response = requests.post(API_URL, json=payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            
            # 결과 파싱
            if isinstance(result, list) and len(result) > 0:
                summary = result[0].get('summary_text', '')
                if summary:
                    # 캐시에 저장
                    st.session_state.summary_cache[cache_key] = summary
                    return summary, None
                else:
                    return None, "요약 결과가 비어있습니다"
            elif isinstance(result, dict):
                if 'error' in result:
                    error_msg = result['error']
                    if 'loading' in error_msg.lower():
                        return None, "⏳ 모델 로딩 중... 20-30초 후 다시 시도하세요"
                    return None, f"API 오류: {error_msg}"
                summary = result.get('summary_text', '')
                if summary:
                    st.session_state.summary_cache[cache_key] = summary
                    return summary, None
            
            return None, "예상치 못한 응답 형식"
        
        elif response.status_code == 503:
            return None, "⏳ 모델 로딩 중입니다. 20-30초 후 다시 시도하세요."
        
        else:
            return None, f"API 오류 (상태 코드: {response.status_code})"
    
    except requests.exceptions.Timeout:
        return None, "요청 시간 초과 (30초)"
    except Exception as e:
        return None, f"오류: {str(e)}"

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
    
    # 탭으로 구분
    tab1, tab2, tab3 = st.tabs(["📝 논문 입력", "🔍 논문 검색", "🎯 키워드 설정"])
    
    # ========== 탭 1: 논문 DOI 직접 입력 ==========
    with tab1:
        st.subheader("DOI 직접 입력")
        st.caption("여러 논문을 분석하려면 한 줄에 하나씩 입력하세요")
        
        # session_state 초기화
        if 'doi_list' not in st.session_state:
            st.session_state.doi_list = ""
        if 'verified_papers' not in st.session_state:
            st.session_state.verified_papers = {}
        if 'doi_widget_key' not in st.session_state:
            st.session_state.doi_widget_key = 0
        
        # 현재 DOI 개수 표시
        current_count = len([d for d in st.session_state.doi_list.split('\n') if d.strip()])
        if current_count > 0:
            st.info(f"📌 현재 {current_count}개의 DOI가 입력되어 있습니다")
        
        doi_input = st.text_area(
            "DOI 목록",
            height=200,
            value=st.session_state.doi_list,
            placeholder="예시:\n10.3389/frai.2020.552258\n10.3389/fnins.2020.592352\n10.3389/fnins.2019.00097",
            help="한 줄에 하나씩 DOI를 입력하세요",
            key=f"doi_input_widget_{st.session_state.doi_widget_key}"
        )
        
        # 값 동기화
        st.session_state.doi_list = doi_input
        
        # DOI 파싱
        current_dois = [doi.strip() for doi in doi_input.split('\n') if doi.strip()]
        
        if current_dois:
            st.success(f"✓ {len(current_dois)}개의 DOI 입력됨")
            
            # 제목 확인 버튼
            if st.button("🔍 논문 제목 확인", key="verify_dois_btn"):
                progress_bar = st.progress(0)
                status = st.empty()
                
                for idx, doi in enumerate(current_dois):
                    if doi not in st.session_state.verified_papers:
                        status.text(f"확인 중... {idx+1}/{len(current_dois)}")
                        
                        # Semantic Scholar API로 논문 정보 가져오기
                        try:
                            url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"
                            params = {
                                'fields': 'title,authors,year,citationCount,abstract'
                            }
                            response = requests.get(url, params=params, timeout=10)
                            
                            if response.status_code == 200:
                                paper = response.json()
                                title = paper.get('title', '제목 없음')
                                year = paper.get('year', 'N/A')
                                authors = paper.get('authors', [])
                                author_str = ', '.join([a.get('name', '') for a in authors[:2]])
                                if len(authors) > 2:
                                    author_str += ' et al.'
                                abstract = paper.get('abstract', '')
                                
                                st.session_state.verified_papers[doi] = {
                                    'title': title,
                                    'year': year,
                                    'authors': author_str,
                                    'abstract': abstract,
                                    'status': 'success'
                                }
                            else:
                                st.session_state.verified_papers[doi] = {
                                    'title': '논문을 찾을 수 없습니다',
                                    'year': 'N/A',
                                    'authors': '',
                                    'abstract': '',
                                    'status': 'error'
                                }
                        except Exception as e:
                            st.session_state.verified_papers[doi] = {
                                'title': f'오류 발생: {str(e)}',
                                'year': 'N/A',
                                'authors': '',
                                'abstract': '',
                                'status': 'error'
                            }
                        
                        time.sleep(1)  # API rate limit
                    
                    progress_bar.progress((idx + 1) / len(current_dois))
                
                status.text("✅ 완료!")
                time.sleep(0.5)
                status.empty()
                progress_bar.empty()
            
            # 확인된 논문 정보 표시
            if st.session_state.verified_papers:
                st.markdown("---")
                st.markdown("**입력된 논문 정보:**")
                
                for i, doi in enumerate(current_dois, 1):
                    if doi in st.session_state.verified_papers:
                        info = st.session_state.verified_papers[doi]
                        
                        if info['status'] == 'success':
                            with st.container():
                                st.markdown(f"**{i}. [{info['year']}] {info['title']}**")
                                st.caption(f"👤 {info['authors']}")
                                st.caption(f"🔗 DOI: {doi}")
                                st.markdown("")
                        else:
                            st.error(f"{i}. ❌ {info['title']}")
                            st.caption(f"DOI: {doi}")
                            st.markdown("")
                    else:
                        st.info(f"{i}. DOI: {doi} (제목 확인 버튼을 눌러주세요)")
            else:
                st.info("💡 '논문 제목 확인' 버튼을 눌러 입력한 논문의 제목을 확인하세요")
                progress_bar = st.progress(0)
                status = st.empty()
                
                for idx, doi in enumerate(current_dois):
                    if doi not in st.session_state.verified_papers:
                        status.text(f"확인 중... {idx+1}/{len(current_dois)}")
                        
                        # Semantic Scholar API로 논문 정보 가져오기
                        try:
                            url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"
                            params = {
                                'fields': 'title,authors,year,citationCount,abstract'
                            }
                            response = requests.get(url, params=params, timeout=10)
                            
                            if response.status_code == 200:
                                paper = response.json()
                                title = paper.get('title', '제목 없음')
                                year = paper.get('year', 'N/A')
                                authors = paper.get('authors', [])
                                author_str = ', '.join([a.get('name', '') for a in authors[:2]])
                                if len(authors) > 2:
                                    author_str += ' et al.'
                                abstract = paper.get('abstract', '')
                                
                                st.session_state.verified_papers[doi] = {
                                    'title': title,
                                    'year': year,
                                    'authors': author_str,
                                    'abstract': abstract,
                                    'status': 'success'
                                }
                            else:
                                st.session_state.verified_papers[doi] = {
                                    'title': '논문을 찾을 수 없습니다',
                                    'year': 'N/A',
                                    'authors': '',
                                    'abstract': '',
                                    'status': 'error'
                                }
                        except Exception as e:
                            st.session_state.verified_papers[doi] = {
                                'title': f'오류 발생: {str(e)}',
                                'year': 'N/A',
                                'authors': '',
                                'abstract': '',
                                'status': 'error'
                            }
                        
                        time.sleep(1)  # API rate limit
                    
                    progress_bar.progress((idx + 1) / len(current_dois))
                
                status.text("✅ 완료!")
                time.sleep(0.5)
                status.empty()
                progress_bar.empty()
            
            # 확인된 논문 정보 표시
            if st.session_state.verified_papers:
                st.markdown("---")
                st.markdown("**입력된 논문 정보:**")
                
                for i, doi in enumerate(current_dois, 1):
                    if doi in st.session_state.verified_papers:
                        info = st.session_state.verified_papers[doi]
                        
                        if info['status'] == 'success':
                            with st.container():
                                st.markdown(f"**{i}. [{info['year']}] {info['title']}**")
                                st.caption(f"👤 {info['authors']}")
                                st.caption(f"🔗 DOI: {doi}")
                                st.markdown("")
                        else:
                            st.error(f"{i}. ❌ {info['title']}")
                            st.caption(f"DOI: {doi}")
                            st.markdown("")
                    else:
                        st.info(f"{i}. DOI: {doi} (제목 확인 버튼을 눌러주세요)")
            else:
                st.info("💡 '논문 제목 확인' 버튼을 눌러 입력한 논문의 제목을 확인하세요")
    
    # ========== 탭 2: 논문 검색 ==========
    with tab2:
        st.subheader("논문 검색")
        st.caption("제목이나 키워드로 논문을 검색하세요")
        
        # Rate Limit 경고
        if 'last_search_time' in st.session_state:
            elapsed = time.time() - st.session_state.last_search_time
            if elapsed < 60:
                remaining = int(60 - elapsed)
                st.warning(f"⏳ API 요청 제한 방지: {remaining}초 후 검색 가능")
        
        search_query = st.text_input(
            "검색어",
            placeholder="예: TOF-MRA vessel segmentation",
            help="논문 제목, 저자, 키워드로 검색"
        )
        
        col1, col2 = st.columns([3, 1])
        with col1:
            search_limit = st.slider("검색 결과 수", 5, 20, 10, help="최대 검색 결과 개수")
        with col2:
            # Rate limit 체크
            can_search = True
            if 'last_search_time' in st.session_state:
                elapsed = time.time() - st.session_state.last_search_time
                if elapsed < 60:
                    can_search = False
            
            search_button = st.button(
                "🔎 검색", 
                key="search_btn", 
                use_container_width=True,
                disabled=not can_search
            )
        
        if search_button and search_query:
            st.session_state.last_search_time = time.time()
            
            with st.spinner("검색 중... (재시도 포함, 최대 15초)"):
                results, error = search_papers(search_query, limit=search_limit)
                
                if error:
                    st.error(f"❌ 검색 실패: {error}")
                    
                    if "429" in error or "요청 제한" in error:
                        st.warning("""
                        **API 요청 제한 초과**
                        
                        Semantic Scholar API는 무료 사용 시 요청 제한이 있습니다.
                        
                        **해결 방법:**
                        1. ⏳ 1-2분 기다렸다가 다시 시도
                        2. 🔍 검색 결과 수를 5개로 줄이기
                        3. 💾 이전 검색 결과가 캐시에 저장되어 있으면 바로 표시됩니다
                        4. 🔄 페이지 새로고침하지 말고 기다리기
                        """)
                    else:
                        st.info("💡 팁:\n- 검색어를 더 일반적으로 바꿔보세요\n- 영어로 검색해보세요\n- 인터넷 연결을 확인하세요")
                elif not results:
                    st.warning("검색 결과가 없습니다")
                    st.info(f"💡 '{search_query}'에 대한 결과가 없습니다. 다른 키워드를 시도해보세요.")
                else:
                    st.success(f"✅ {len(results)}개의 논문을 찾았습니다")
                    st.info("💡 원하는 논문을 체크하고 하단의 '✅ 선택한 논문 추가' 버튼을 클릭하세요")
                    # 검색 결과를 세션 스테이트에 저장
                    st.session_state.search_results = results
        
        # 검색 결과 표시
        if 'search_results' in st.session_state and st.session_state.search_results:
            st.markdown("---")
            st.markdown("**검색 결과:**")
            
            selected_papers = []
            for i, paper in enumerate(st.session_state.search_results):
                external_ids = paper.get('externalIds', {}) or {}
                doi = external_ids.get('DOI', '')
                
                title = paper.get('title', 'No title')
                authors = paper.get('authors', [])
                author_str = ', '.join([a.get('name', '') for a in authors[:2]])
                if len(authors) > 2:
                    author_str += ' et al.'
                year = paper.get('year', 'N/A')
                citations = paper.get('citationCount', 0) or 0
                venue = paper.get('venue', 'N/A')
                
                # 체크박스로 선택
                col1, col2 = st.columns([4, 1])
                with col1:
                    selected = st.checkbox(
                        f"**[{year}] {title}**",
                        key=f"paper_check_{i}",
                        help=f"{author_str}\n저널: {venue}\n인용수: {citations}"
                    )
                    if selected and doi:
                        selected_papers.append(doi)
                    
                    st.caption(f"👤 {author_str} | 📚 {venue} | 📊 인용: {citations}회")
                    if doi:
                        st.caption(f"🔗 DOI: {doi}")
                    else:
                        st.caption(f"⚠️ DOI 없음 - 추가 불가")
                with col2:
                    paper_url = paper.get('url', '')
                    if not paper_url:
                        paper_id = paper.get('paperId', '')
                        paper_url = f'https://www.semanticscholar.org/paper/{paper_id}'
                    st.markdown(f"[📄 상세]({paper_url})")
                
                st.markdown("")
            
            # 선택된 논문을 DOI 입력창에 추가
            st.markdown("---")
            col1, col2 = st.columns([2, 1])
            with col1:
                if selected_papers:
                    st.info(f"✓ {len(selected_papers)}개 논문 선택됨")
                else:
                    st.warning("논문을 선택하세요")
            with col2:
                if st.button("✅ 선택한 논문 추가", key="add_selected", disabled=len(selected_papers)==0, use_container_width=True):
                    # 현재 DOI 리스트 가져오기
                    current_dois = st.session_state.doi_list.strip()
                    
                    # 새로 추가할 DOI
                    new_dois_text = '\n'.join(selected_papers)
                    
                    # 합치기
                    if current_dois:
                        combined = current_dois + '\n' + new_dois_text
                    else:
                        combined = new_dois_text
                    
                    # session_state 업데이트 (여러 번 설정)
                    st.session_state.doi_list = combined
                    
                    # 위젯 key 변경으로 강제 리렌더링
                    st.session_state.doi_widget_key += 1
                    
                    # verified_papers 초기화
                    st.session_state.verified_papers = {}
                    
                    # 성공 메시지
                    st.success(f"✅ {len(selected_papers)}개 논문이 추가되었습니다!")
                    st.info(f"📋 추가된 DOI:\n" + '\n'.join([f"• {doi[:30]}..." for doi in selected_papers]))
                    
                    # 검색 결과 초기화
                    st.session_state.search_results = []
                    
                    time.sleep(1.5)
                    st.rerun()
        
        # 검색 팁
        with st.expander("💡 검색 팁 및 문제 해결"):
            st.markdown("""
            **효과적인 검색 방법:**
            - **일반적인 주제**: `cerebrovascular segmentation`
            - **특정 방법**: `U-Net brain vessel deep learning`
            - **질병 중심**: `stroke aneurysm detection MRI`
            - **저자 포함**: `Livne cerebrovascular`
            - **연도 제한**: `TOF-MRA 2020`
            
            **검색이 안 될 때:**
            1. 검색어를 더 짧고 일반적으로 바꾸기
            2. 영어로 검색하기
            3. 특수문자 제거하기 (-, _, 등)
            4. 약어 풀어쓰기 (MRA → Magnetic Resonance Angiography)
            
            **API 요청 제한 (429 에러) 해결:**
            - ⏳ **1-2분 기다리기** (가장 확실)
            - 🔍 검색 결과 수를 5개로 줄이기
            - 💾 같은 검색어는 캐시에서 즉시 로드
            - ⚠️ 너무 자주 검색하지 않기 (1분에 1회 권장)
            
            **대안:**
            - DOI를 직접 입력하면 제한 없음
            - Google Scholar에서 DOI 찾아서 붙여넣기
            """)
            
            # 캐시 관리
            if 'search_cache' in st.session_state and st.session_state.search_cache:
                st.markdown(f"**캐시 저장됨:** {len(st.session_state.search_cache)}개 검색")
                if st.button("🗑️ 캐시 지우기", key="clear_cache"):
                    st.session_state.search_cache = {}
                    st.success("캐시가 삭제되었습니다")
    
    # ========== 탭 3: 키워드 설정 ==========
    with tab3:
        st.subheader("Relevance 키워드")
        st.caption("관련성 점수 계산에 사용할 키워드를 설정하세요")
        
        # 기본 키워드
        default_keywords = {
            'core': ['TOF-MRA', 'TOF MRA', 'time-of-flight', 'cerebrovascular', 
                    'brain vessel', 'vessel segmentation', 'intracranial'],
            'method': ['deep learning', 'U-Net', 'CNN', 'neural network', 
                      'segmentation', 'VMTK', 'centerline', 'extraction'],
            'morphology': ['morphology', 'tortuosity', 'aging', 'diameter', 
                          'bifurcation', 'circle of willis', 'CoW']
        }
        
        # 세션 스테이트 초기화
        if 'custom_keywords' not in st.session_state:
            st.session_state.custom_keywords = default_keywords.copy()
        
        if 'core_kw_text' not in st.session_state:
            st.session_state.core_kw_text = ', '.join(st.session_state.custom_keywords['core'])
        if 'method_kw_text' not in st.session_state:
            st.session_state.method_kw_text = ', '.join(st.session_state.custom_keywords['method'])
        if 'morphology_kw_text' not in st.session_state:
            st.session_state.morphology_kw_text = ', '.join(st.session_state.custom_keywords['morphology'])
        
        st.markdown("**Core Keywords (40% 가중치)**")
        core_text = st.text_area(
            "핵심 키워드",
            value=st.session_state.core_kw_text,
            height=80,
            help="쉼표로 구분하세요",
            key="core_keywords_widget"
        )
        
        st.markdown("**Method Keywords (30% 가중치)**")
        method_text = st.text_area(
            "방법론 키워드",
            value=st.session_state.method_kw_text,
            height=80,
            help="쉼표로 구분하세요",
            key="method_keywords_widget"
        )
        
        st.markdown("**Morphology Keywords (30% 가중치)**")
        morphology_text = st.text_area(
            "형태학 키워드",
            value=st.session_state.morphology_kw_text,
            height=80,
            help="쉼표로 구분하세요",
            key="morphology_keywords_widget"
        )
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("💾 키워드 저장", key="save_keywords"):
                st.session_state.core_kw_text = core_text
                st.session_state.method_kw_text = method_text
                st.session_state.morphology_kw_text = morphology_text
                st.session_state.custom_keywords = {
                    'core': [k.strip() for k in core_text.split(',') if k.strip()],
                    'method': [k.strip() for k in method_text.split(',') if k.strip()],
                    'morphology': [k.strip() for k in morphology_text.split(',') if k.strip()]
                }
                st.success("키워드가 저장되었습니다!")
        
        with col2:
            if st.button("🔄 기본값 복원", key="reset_keywords"):
                st.session_state.custom_keywords = default_keywords.copy()
                st.session_state.core_kw_text = ', '.join(default_keywords['core'])
                st.session_state.method_kw_text = ', '.join(default_keywords['method'])
                st.session_state.morphology_kw_text = ', '.join(default_keywords['morphology'])
                st.rerun()
    
    st.markdown("---")
    
    # DOI 파싱 (session_state에서 가져오기)
    doi_input_text = st.session_state.get('doi_list', '').strip()
    dois = [doi.strip() for doi in doi_input_text.split('\n') if doi.strip()]
    
    if dois:
        st.success(f"✅ {len(dois)}개의 논문이 입력되었습니다")
        with st.expander("📋 입력된 DOI 목록 확인"):
            for i, doi in enumerate(dois, 1):
                st.code(f"{i}. {doi}")
        
        # 새로 추가된 논문 알림
        if 'last_doi_count' not in st.session_state:
            st.session_state.last_doi_count = 0
        
        if len(dois) > st.session_state.last_doi_count:
            added_count = len(dois) - st.session_state.last_doi_count
            st.balloons()
            st.success(f"🎉 {added_count}개의 새 논문이 추가되었습니다!")
        
        st.session_state.last_doi_count = len(dois)
    else:
        st.warning("⚠️ 논문이 입력되지 않았습니다")
        st.info("""
        💡 **논문을 추가하는 방법:**
        1. 🔍 논문 검색 탭에서 검색 후 선택하여 추가
        2. 📝 논문 입력 탭에서 DOI 직접 입력
        """)
    
    st.markdown("---")
    
    st.markdown("---")
    
    # Depth 설정
    st.subheader("🔧 탐색 깊이 설정")
    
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
    st.subheader("📁 출력 디렉토리")
    output_dir = st.text_input(
        "저장 경로",
        value="./output",
        help="결과 파일이 저장될 폴더"
    )
    
    st.markdown("---")
    
    # 분석 시작 버튼
    button_disabled = len(dois) == 0
    
    if button_disabled:
        st.error("❌ 논문을 먼저 추가하세요")
        st.info("위의 '🔍 논문 검색' 또는 '📝 논문 입력' 탭을 사용하세요")
    
    analyze_button = st.button(
        "🚀 분석 시작" if not button_disabled else "⚠️ 논문을 추가하세요",
        type="primary",
        use_container_width=True,
        disabled=button_disabled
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
    
    # 커스텀 키워드 적용
    if 'custom_keywords' in st.session_state:
        builder.relevance_keywords = st.session_state.custom_keywords
    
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
    
    # 결과 표시 탭
    result_tab1, result_tab2, result_tab3, result_tab4 = st.tabs(["📋 논문 목록", "🌐 네트워크 그래프", "📖 상세보기", "📝 논문 요약"])
    
    # ========== 탭 1: 논문 목록 테이블 ==========
    with result_tab1:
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
    
    # ========== 탭 2: 네트워크 그래프 ==========
    with result_tab2:
        st.subheader("🌐 논문 네트워크 그래프")
        
        if st.session_state.network_builder:
            # 시각화 생성
            with st.spinner("그래프 생성 중..."):
                # JSON 데이터 준비
                json_data = {
                    'papers': st.session_state.network_builder.papers,
                    'edges': st.session_state.network_builder.edges,
                    'metadata': {
                        'created_at': datetime.now().isoformat(),
                        'total_papers': len(st.session_state.network_builder.papers),
                        'total_edges': len(st.session_state.network_builder.edges)
                    }
                }
                
                # 임시 JSON 파일 저장
                temp_json = os.path.join(output_dir, 'temp_network.json')
                with open(temp_json, 'w', encoding='utf-8') as f:
                    json.dump(json_data, f, indent=2, ensure_ascii=False)
                
                # 시각화 생성
                try:
                    visualizer = PaperNetworkVisualizer(temp_json)
                    temp_html = os.path.join(output_dir, 'temp_graph.html')
                    visualizer.create_interactive_graph(temp_html)
                    
                    # HTML 파일 읽기
                    with open(temp_html, 'r', encoding='utf-8') as f:
                        html_content = f.read()
                    
                    # Streamlit에 임베드
                    components.html(html_content, height=900, scrolling=True)
                    
                    st.success("💡 그래프를 드래그하여 이동하고, 스크롤로 확대/축소할 수 있습니다")
                    st.info("🔴 빨강: Depth 0 (기준 논문) | 🔵 청록: Depth 1 | 🟢 연한 청록: Depth 2")
                    
                except Exception as e:
                    st.error(f"그래프 생성 오류: {str(e)}")
                    st.info("대신 JSON 파일을 다운로드하여 별도로 시각화할 수 있습니다")
        else:
            st.info("네트워크 데이터가 없습니다")
    
    # ========== 탭 3: 논문 상세보기 ==========
    with result_tab3:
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
    
    # ========== 탭 4: 논문 요약 ==========
    with result_tab4:
        st.subheader("📝 논문 AI 요약")
        st.caption("분석 결과에서 DOI를 복사하여 논문을 요약하세요")
        
        # DOI 입력 방법 선택
        input_method = st.radio(
            "DOI 입력 방법",
            ["직접 입력", "테이블에서 선택"],
            horizontal=True
        )
        
        selected_doi = None
        
        if input_method == "직접 입력":
            selected_doi = st.text_input(
                "논문 DOI 입력",
                placeholder="예: 10.3389/frai.2020.552258",
                help="요약하고 싶은 논문의 DOI를 입력하세요"
            )
        else:
            # 테이블에서 선택
            if len(filtered_df) > 0:
                # DOI 리스트 생성
                doi_options = filtered_df[filtered_df['doi'] != '']['doi'].tolist()
                if doi_options:
                    # 제목과 함께 표시
                    display_options = []
                    for _, row in filtered_df[filtered_df['doi'] != ''].iterrows():
                        display_text = f"[{row['year']}] {row['title'][:50]}... (DOI: {row['doi']})"
                        display_options.append(display_text)
                    
                    selected_display = st.selectbox(
                        "논문 선택",
                        options=display_options,
                        help="요약할 논문을 선택하세요"
                    )
                    
                    # DOI 추출
                    if selected_display:
                        selected_doi = selected_display.split("DOI: ")[1].rstrip(")")
                else:
                    st.warning("DOI가 있는 논문이 없습니다")
            else:
                st.info("먼저 논문 분석을 실행하세요")
        
        # 요약 버튼
        if selected_doi and selected_doi.strip():
            st.markdown("---")
            
            if st.button("🤖 AI 요약 생성", type="primary", use_container_width=True):
                with st.spinner("논문 정보를 가져오는 중..."):
                    # Semantic Scholar에서 논문 정보 가져오기
                    try:
                        url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{selected_doi.strip()}"
                        params = {
                            'fields': 'title,authors,year,citationCount,abstract,venue,publicationDate,referenceCount,influentialCitationCount,externalIds'
                        }
                        response = requests.get(url, params=params, timeout=10)
                        
                        if response.status_code == 200:
                            paper = response.json()
                            
                            # 논문 정보 표시
                            st.success("✅ 논문 정보를 성공적으로 가져왔습니다!")
                            st.markdown("---")
                            
                            # 기본 정보
                            st.markdown(f"### {paper.get('title', 'N/A')}")
                            
                            col1, col2 = st.columns([2, 1])
                            
                            with col1:
                                authors = paper.get('authors', [])
                                author_str = ', '.join([a.get('name', '') for a in authors[:3]])
                                if len(authors) > 3:
                                    author_str += f' et al. ({len(authors)} authors total)'
                                
                                st.markdown(f"**👤 저자:** {author_str}")
                                st.markdown(f"**📅 연도:** {paper.get('year', 'N/A')}")
                                st.markdown(f"**📚 저널:** {paper.get('venue', 'N/A')}")
                                st.markdown(f"**📊 인용수:** {paper.get('citationCount', 0)}")
                                st.markdown(f"**⭐ 영향력 있는 인용:** {paper.get('influentialCitationCount', 0)}")
                                st.markdown(f"**🔗 참고문헌:** {paper.get('referenceCount', 0)}개")
                            
                            with col2:
                                st.markdown("**링크:**")
                                if paper.get('externalIds', {}).get('DOI'):
                                    doi = paper['externalIds']['DOI']
                                    st.markdown(f"🔗 [DOI Link](https://doi.org/{doi})")
                                    st.markdown(f"📄 [PDF (Sci-Hub)](https://sci-hub.se/{doi})")
                                
                                paper_id = paper.get('paperId')
                                if paper_id:
                                    st.markdown(f"🔬 [Semantic Scholar](https://www.semanticscholar.org/paper/{paper_id})")
                            
                            st.markdown("---")
                            
                            # 초록
                            abstract = paper.get('abstract', '')
                            if abstract:
                                st.markdown("### 📄 초록")
                                with st.expander("전체 초록 보기", expanded=True):
                                    st.write(abstract)
                                
                                st.markdown("---")
                                
                                # AI 요약 생성
                                with st.spinner("🤖 AI가 논문을 요약하는 중... (20-30초 소요)"):
                                    summary, error = summarize_abstract(abstract)
                                    
                                    if summary:
                                        st.success("✅ 요약 완성!")
                                        st.markdown("### ✨ AI 요약")
                                        
                                        # 요약 결과를 박스로 표시
                                        st.info(summary)
                                        
                                        # 요약 저장 버튼
                                        col1, col2 = st.columns(2)
                                        with col1:
                                            # 클립보드 복사
                                            st.code(summary, language=None)
                                        with col2:
                                            st.markdown("**💾 요약 저장:**")
                                            summary_text = f"# {paper.get('title', 'N/A')}\n\n"
                                            summary_text += f"**저자:** {author_str}\n"
                                            summary_text += f"**연도:** {paper.get('year', 'N/A')}\n\n"
                                            summary_text += f"## AI 요약\n{summary}\n\n"
                                            summary_text += f"## 원본 초록\n{abstract}\n"
                                            
                                            st.download_button(
                                                label="📥 TXT 다운로드",
                                                data=summary_text,
                                                file_name=f"summary_{selected_doi.replace('/', '_')}.txt",
                                                mime="text/plain"
                                            )
                                    
                                    elif error:
                                        st.error(f"❌ 요약 생성 실패: {error}")
                                        
                                        if "모델 로딩" in error:
                                            st.info("""
                                            **💡 모델 로딩 중입니다**
                                            
                                            Hugging Face 서버에서 AI 모델을 로드하고 있습니다.
                                            20-30초 기다렸다가 다시 시도하세요.
                                            """)
                                        else:
                                            st.info("원본 초록을 참고하세요")
                            else:
                                st.warning("⚠️ 이 논문은 초록이 제공되지 않습니다")
                                st.info("💡 PDF 링크를 통해 전문을 확인하세요")
                        
                        else:
                            st.error(f"❌ 논문을 찾을 수 없습니다 (상태 코드: {response.status_code})")
                            st.info("DOI를 다시 확인해주세요")
                    
                    except Exception as e:
                        st.error(f"❌ 오류 발생: {str(e)}")
        
        else:
            st.info("💡 DOI를 입력하거나 테이블에서 논문을 선택하세요")
            
            # 사용 가이드
            with st.expander("📖 사용 방법"):
                st.markdown("""
                **논문 요약 방법:**
                
                1. **DOI 입력 방법 선택**
                   - 직접 입력: DOI를 복사하여 붙여넣기
                   - 테이블에서 선택: 분석 결과에서 논문 선택
                
                2. **🤖 AI 요약 생성 클릭**
                   - 논문 정보 자동 로드
                   - AI가 초록을 요약 (20-30초)
                
                3. **결과 확인**
                   - 📄 전체 초록
                   - ✨ AI 요약 (50-150단어)
                   - 🔗 PDF 링크
                
                **💡 팁:**
                - 첫 요약은 20-30초 소요 (모델 로딩)
                - 이후 요약은 2-5초로 빠름
                - 같은 논문은 캐시에서 즉시 로드
                """)
    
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
    st.info("👈 왼쪽 사이드바에서 DOI를 입력하거나 논문을 검색하고 '분석 시작' 버튼을 클릭하세요.")
    
    st.markdown("### 📖 사용 방법")
    st.markdown("""
    1. **사이드바에서 논문 입력**
       - 방법 1: DOI 직접 입력 → 제목 확인
       - 방법 2: 키워드로 검색 → 선택 → 추가
    2. **설정 조정**: Depth 1/2 limit, 출력 디렉토리 설정
    3. **키워드 커스터마이징** (선택사항): Relevance Score 계산용
    4. **분석 시작**: 버튼 클릭하면 자동으로 논문 네트워크 구축 (20-30분 소요)
    5. **결과 확인**: 
       - 📋 논문 목록: 테이블로 필터링/정렬/검색
       - 🌐 네트워크 그래프: 시각화
       - 📖 상세보기: 초록, PDF 링크, 메모 작성
    6. **다운로드**: CSV, JSON으로 결과 저장
    """)
    
    col1, col2 = st.columns(2)
    
    with col1:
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
    
    with col2:
        st.markdown("### 🔍 논문 검색 시 주의사항")
        st.warning("""
        **API 요청 제한:**
        - Semantic Scholar API는 무료 사용 시 요청 제한이 있습니다
        - 너무 자주 검색하면 1-2분간 검색 불가 (429 에러)
        - **권장**: 1분에 1회 검색
        - **팁**: 같은 검색은 캐시에서 즉시 로드됩니다
        """)
        
        st.markdown("### ✨ 새로운 기능")
        st.success("""
        - ✅ 논문 검색으로 DOI 찾기
        - ✅ DOI 입력 시 제목 확인
        - ✅ 키워드 커스터마이징
        - ✅ 네트워크 그래프 시각화
        - ✅ 검색 결과 캐싱
        """)
