"""
TOF-MRA 논문 네트워크 구축 도구
기준 논문: BRAVE-NET (2020)
Depth: 2 levels (1차 ref 10개 → 각각의 top 5개 ref)
"""

import requests
import pandas as pd
import json
import time
import os
from datetime import datetime
from typing import Dict, List, Tuple
import re
from collections import defaultdict

# API 설정
SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1"
PUBMED_API = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

class PaperNetworkBuilder:
    def __init__(self):
        self.papers = {}  # paper_id -> paper_info
        self.edges = []   # citation relationships
        self.relevance_keywords = {
            'core': ['TOF-MRA', 'TOF MRA', 'time-of-flight', 'cerebrovascular', 
                     'brain vessel', 'vessel segmentation', 'intracranial'],
            'method': ['deep learning', 'U-Net', 'CNN', 'neural network', 
                      'segmentation', 'VMTK', 'centerline', 'extraction'],
            'morphology': ['morphology', 'tortuosity', 'aging', 'diameter', 
                          'bifurcation', 'circle of willis', 'CoW'],
        }
        
    def get_paper_from_semantic_scholar(self, paper_id: str, id_type: str = 'DOI') -> Dict:
        """Semantic Scholar API로 논문 정보 가져오기"""
        fields = "paperId,title,authors,year,citationCount,abstract,references,journal,openAccessPdf,externalIds"
        
        if id_type == 'DOI':
            url = f"{SEMANTIC_SCHOLAR_API}/paper/DOI:{paper_id}"
        else:
            url = f"{SEMANTIC_SCHOLAR_API}/paper/{paper_id}"
            
        params = {'fields': fields}
        
        try:
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                print(f"Error fetching paper {paper_id}: {response.status_code}")
                return None
        except Exception as e:
            print(f"Exception fetching paper {paper_id}: {str(e)}")
            return None
    
    def calculate_relevance_score(self, paper: Dict) -> float:
        """논문의 관련성 점수 계산 (0-1)"""
        if not paper:
            return 0.0
            
        score = 0.0
        title = paper.get('title', '') or ''
        abstract = paper.get('abstract', '') or ''
        text = title.lower() + ' ' + abstract.lower()
        
        # 키워드 매칭 (60%)
        keyword_score = 0.0
        for category, keywords in self.relevance_keywords.items():
            category_weight = {'core': 0.4, 'method': 0.3, 'morphology': 0.3}
            matched = sum(1 for kw in keywords if kw.lower() in text)
            keyword_score += (matched / len(keywords)) * category_weight.get(category, 0.1)
        
        score += keyword_score * 0.6
        
        # Citation count (20%)
        citations = paper.get('citationCount', 0)
        if citations is None:
            citations = 0
        if citations > 0:
            citation_score = min(citations / 100, 1.0)  # 100 이상은 max
            score += citation_score * 0.2
        
        # Year recency (20%)
        year = paper.get('year')
        if year and isinstance(year, int):
            year_score = max(0, min(1.0, (year - 2000) / 25))  # 2000-2025 범위
            score += year_score * 0.2
            
        return min(score, 1.0)
    
    def extract_paper_info(self, paper: Dict, depth: int, parent_id: str = None) -> Dict:
        """논문 정보 추출 및 구조화"""
        if not paper:
            return None
            
        paper_id = paper.get('paperId', '')
        
        # 저자 정보 추출
        authors = paper.get('authors', [])
        author_names = [a.get('name', '') for a in authors[:3]]  # 첫 3명만
        if len(authors) > 3:
            author_names.append('et al.')
        
        # 저널 정보
        journal_info = paper.get('journal', {})
        if journal_info is None:
            journal_info = {}
        journal_name = journal_info.get('name', 'N/A')
        
        # External IDs
        external_ids = paper.get('externalIds', {})
        if external_ids is None:
            external_ids = {}
        doi = external_ids.get('DOI', '')
        pmid = external_ids.get('PubMed', '')
        
        info = {
            'paper_id': paper_id,
            'title': paper.get('title', ''),
            'authors': ', '.join(author_names),
            'year': paper.get('year', 'N/A'),
            'journal': journal_name,
            'citations': paper.get('citationCount', 0) if paper.get('citationCount') is not None else 0,
            'doi': doi,
            'pmid': pmid,
            'abstract': paper.get('abstract', '')[:500] if paper.get('abstract') else '',  # 500자로 제한
            'depth': depth,
            'parent_id': parent_id,
            'relevance_score': self.calculate_relevance_score(paper),
            'url': f"https://www.semanticscholar.org/paper/{paper_id}"
        }
        
        return info
    
    def get_references(self, paper_id: str, limit: int = 50) -> List[Dict]:
        """논문의 references 가져오기"""
        url = f"{SEMANTIC_SCHOLAR_API}/paper/{paper_id}/references"
        params = {
            'fields': 'paperId,title,authors,year,citationCount,abstract,journal,externalIds',
            'limit': limit
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return [ref.get('citedPaper') for ref in data.get('data', []) if ref.get('citedPaper')]
            else:
                print(f"Error fetching references for {paper_id}: {response.status_code}")
                return []
        except Exception as e:
            print(f"Exception fetching references: {str(e)}")
            return []
    
    def build_network(self, seed_doi: str, depth1_limit: int = 10, depth2_limit: int = 5):
        """논문 네트워크 구축"""
        print(f"\n{'='*60}")
        print("논문 네트워크 구축 시작")
        print(f"{'='*60}\n")
        
        # Depth 0: 기준 논문
        print("Depth 0: 기준 논문 수집 중...")
        seed_paper = self.get_paper_from_semantic_scholar(seed_doi, 'DOI')
        
        if not seed_paper:
            print("기준 논문을 찾을 수 없습니다!")
            return
        
        seed_info = self.extract_paper_info(seed_paper, depth=0)
        seed_id = seed_info['paper_id']
        self.papers[seed_id] = seed_info
        
        print(f"✓ 기준 논문: {seed_info['title']}")
        print(f"  저자: {seed_info['authors']}")
        print(f"  연도: {seed_info['year']}")
        print(f"  인용수: {seed_info['citations']}\n")
        
        # Depth 1: 1차 references
        print(f"Depth 1: 1차 references 수집 중 (최대 {depth1_limit}개)...")
        time.sleep(1)  # API rate limit
        
        depth1_refs = self.get_references(seed_id, limit=50)
        
        # Relevance score로 정렬하여 top N 선택
        depth1_candidates = []
        for ref in depth1_refs:
            if ref:
                info = self.extract_paper_info(ref, depth=1, parent_id=seed_id)
                if info:
                    depth1_candidates.append((info, ref))
        
        depth1_candidates.sort(key=lambda x: x[0]['relevance_score'], reverse=True)
        depth1_selected = depth1_candidates[:depth1_limit]
        
        print(f"✓ {len(depth1_selected)}개의 관련성 높은 1차 references 선택\n")
        
        for i, (info, ref_paper) in enumerate(depth1_selected, 1):
            paper_id = info['paper_id']
            self.papers[paper_id] = info
            self.edges.append({
                'source': seed_id,
                'target': paper_id,
                'depth': 1
            })
            print(f"  {i}. [{info['year']}] {info['title'][:60]}...")
            print(f"     Relevance: {info['relevance_score']:.3f}, Citations: {info['citations']}")
        
        # Depth 2: 2차 references
        print(f"\nDepth 2: 2차 references 수집 중 (각 논문당 최대 {depth2_limit}개)...")
        
        depth2_count = 0
        for i, (depth1_info, _) in enumerate(depth1_selected, 1):
            paper_id = depth1_info['paper_id']
            print(f"\n  [{i}/{len(depth1_selected)}] {depth1_info['title'][:50]}... 의 references 처리 중")
            
            time.sleep(1)  # API rate limit
            depth2_refs = self.get_references(paper_id, limit=30)
            
            # Relevance score로 정렬하여 top N 선택
            depth2_candidates = []
            for ref in depth2_refs:
                if ref:
                    # 이미 수집된 논문은 skip
                    ref_id = ref.get('paperId', '')
                    if ref_id and ref_id not in self.papers:
                        info = self.extract_paper_info(ref, depth=2, parent_id=paper_id)
                        if info:
                            depth2_candidates.append(info)
            
            depth2_candidates.sort(key=lambda x: x['relevance_score'], reverse=True)
            depth2_selected = depth2_candidates[:depth2_limit]
            
            for info in depth2_selected:
                ref_id = info['paper_id']
                self.papers[ref_id] = info
                self.edges.append({
                    'source': paper_id,
                    'target': ref_id,
                    'depth': 2
                })
                depth2_count += 1
                
            print(f"     → {len(depth2_selected)}개 선택 (총 {depth2_count}개)")
        
        print(f"\n{'='*60}")
        print(f"네트워크 구축 완료!")
        print(f"  총 논문 수: {len(self.papers)}")
        print(f"  - Depth 0: 1개")
        print(f"  - Depth 1: {len([p for p in self.papers.values() if p['depth'] == 1])}개")
        print(f"  - Depth 2: {len([p for p in self.papers.values() if p['depth'] == 2])}개")
        print(f"  총 연결 수: {len(self.edges)}")
        print(f"{'='*60}\n")
    
    def export_to_excel(self, filename: str):
        """엑셀 파일로 출력"""
        print(f"엑셀 파일 생성 중: {filename}")
        
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:
            # Sheet 1: 전체 논문 리스트
            df_all = pd.DataFrame(self.papers.values())
            df_all = df_all.sort_values(['depth', 'relevance_score'], ascending=[True, False])
            df_all = df_all[['depth', 'title', 'authors', 'year', 'journal', 
                           'citations', 'relevance_score', 'abstract', 'doi', 'pmid', 'url']]
            df_all.to_excel(writer, sheet_name='All_Papers', index=False)
            
            # Sheet 2: Depth 0 (기준 논문)
            df_d0 = df_all[df_all['depth'] == 0]
            df_d0.to_excel(writer, sheet_name='Depth_0_Core', index=False)
            
            # Sheet 3: Depth 1
            df_d1 = df_all[df_all['depth'] == 1]
            df_d1.to_excel(writer, sheet_name='Depth_1_Primary', index=False)
            
            # Sheet 4: Depth 2
            df_d2 = df_all[df_all['depth'] == 2]
            df_d2.to_excel(writer, sheet_name='Depth_2_Secondary', index=False)
            
            # Sheet 5: Citation Network
            df_edges = pd.DataFrame(self.edges)
            if not df_edges.empty:
                # 논문 제목 추가
                df_edges['source_title'] = df_edges['source'].map(
                    lambda x: self.papers.get(x, {}).get('title', '')[:50]
                )
                df_edges['target_title'] = df_edges['target'].map(
                    lambda x: self.papers.get(x, {}).get('title', '')[:50]
                )
                df_edges = df_edges[['source_title', 'target_title', 'depth']]
                df_edges.to_excel(writer, sheet_name='Citation_Network', index=False)
            
            # Sheet 6: Summary Statistics
            summary_data = {
                'Metric': [
                    'Total Papers',
                    'Depth 0 (Core)',
                    'Depth 1 (Primary)',
                    'Depth 2 (Secondary)',
                    'Total Citations',
                    'Average Relevance Score',
                    'Year Range',
                    'Most Cited Paper'
                ],
                'Value': [
                    len(self.papers),
                    len([p for p in self.papers.values() if p['depth'] == 0]),
                    len([p for p in self.papers.values() if p['depth'] == 1]),
                    len([p for p in self.papers.values() if p['depth'] == 2]),
                    len(self.edges),
                    f"{sum(p['relevance_score'] for p in self.papers.values()) / len(self.papers):.3f}",
                    f"{min(p['year'] for p in self.papers.values() if p['year'] != 'N/A')} - "
                    f"{max(p['year'] for p in self.papers.values() if p['year'] != 'N/A')}",
                    max(self.papers.values(), key=lambda x: x['citations'])['title'][:50]
                ]
            }
            df_summary = pd.DataFrame(summary_data)
            df_summary.to_excel(writer, sheet_name='Summary', index=False)
        
        print(f"✓ 엑셀 파일 생성 완료: {filename}\n")
    
    def save_json(self, filename: str):
        """JSON 형식으로 저장"""
        data = {
            'papers': self.papers,
            'edges': self.edges,
            'metadata': {
                'created_at': datetime.now().isoformat(),
                'total_papers': len(self.papers),
                'total_edges': len(self.edges)
            }
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        print(f"✓ JSON 파일 저장 완료: {filename}\n")


def main():
    """메인 실행 함수"""
    
    # ==================== 설정 부분 ====================
    # BRAVE-NET DOI
    BRAVE_NET_DOI = "10.3389/frai.2020.552258"
    
    # 출력 디렉토리 설정 (원하는 경로로 변경하세요)
    OUTPUT_DIR = "./output"  # 예: "./results", "/Users/jongun/Desktop/papers" 등
    
    # Depth 설정
    DEPTH1_LIMIT = 10  # 1차 references 개수
    DEPTH2_LIMIT = 5   # 2차 references 개수 (각 논문당)
    # ==================================================
    
    # 출력 디렉토리 생성 (없으면 자동 생성)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"\n출력 디렉토리: {os.path.abspath(OUTPUT_DIR)}\n")
    
    # 네트워크 빌더 초기화
    builder = PaperNetworkBuilder()
    
    # 네트워크 구축
    builder.build_network(
        seed_doi=BRAVE_NET_DOI,
        depth1_limit=DEPTH1_LIMIT,
        depth2_limit=DEPTH2_LIMIT
    )
    
    # 결과 저장
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_file = os.path.join(OUTPUT_DIR, f"TOF_MRA_Literature_Map_{timestamp}.xlsx")
    json_file = os.path.join(OUTPUT_DIR, f"paper_network_{timestamp}.json")
    
    builder.export_to_excel(excel_file)
    builder.save_json(json_file)
    
    print("="*60)
    print("모든 작업 완료!")
    print(f"  - 엑셀 파일: {excel_file}")
    print(f"  - JSON 파일: {json_file}")
    print("="*60)


if __name__ == "__main__":
    main()
