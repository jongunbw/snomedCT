"""
논문 네트워크 그래프 시각화
Interactive HTML 그래프 생성
"""

import json
import networkx as nx
from pyvis.network import Network
import pandas as pd


class PaperNetworkVisualizer:
    def __init__(self, json_file: str):
        """JSON 파일에서 네트워크 데이터 로드"""
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.papers = data['papers']
        self.edges = data['edges']
        self.G = nx.DiGraph()
        self._build_graph()
    
    def _build_graph(self):
        """NetworkX 그래프 구축"""
        # 노드 추가
        for paper_id, paper in self.papers.items():
            self.G.add_node(
                paper_id,
                title=paper['title'],
                authors=paper['authors'],
                year=paper['year'],
                citations=paper['citations'],
                depth=paper['depth'],
                relevance=paper['relevance_score'],
                url=paper['url']
            )
        
        # 엣지 추가
        for edge in self.edges:
            self.G.add_edge(edge['source'], edge['target'])
    
    def create_interactive_graph(self, output_file: str = "citation_network.html"):
        """Interactive HTML 그래프 생성"""
        print(f"Interactive 그래프 생성 중: {output_file}")
        
        # Pyvis 네트워크 초기화
        net = Network(
            height="900px",
            width="100%",
            bgcolor="#ffffff",
            font_color="#000000",
            directed=True
        )
        
        # 물리 엔진 설정
        net.set_options("""
        {
          "physics": {
            "enabled": true,
            "hierarchicalRepulsion": {
              "centralGravity": 0.3,
              "springLength": 200,
              "springConstant": 0.01,
              "nodeDistance": 150,
              "damping": 0.09
            },
            "solver": "hierarchicalRepulsion"
          },
          "layout": {
            "hierarchical": {
              "enabled": true,
              "levelSeparation": 200,
              "nodeSpacing": 150,
              "treeSpacing": 200,
              "direction": "UD",
              "sortMethod": "directed"
            }
          },
          "edges": {
            "arrows": {
              "to": {
                "enabled": true,
                "scaleFactor": 0.5
              }
            },
            "smooth": {
              "type": "cubicBezier",
              "forceDirection": "vertical"
            }
          }
        }
        """)
        
        # 노드 추가
        for node_id in self.G.nodes():
            node_data = self.G.nodes[node_id]
            
            # Depth별 색상
            depth_colors = {
                0: "#FF6B6B",  # 빨강 - Core
                1: "#4ECDC4",  # 청록 - Primary
                2: "#95E1D3"   # 연한 청록 - Secondary
            }
            color = depth_colors.get(node_data['depth'], "#CCCCCC")
            
            # Relevance score에 따른 크기 (10-50)
            size = 20 + (node_data['relevance'] * 30)
            
            # Hover 정보
            title = f"""
            <b>{node_data['title']}</b><br>
            Authors: {node_data['authors']}<br>
            Year: {node_data['year']}<br>
            Citations: {node_data['citations']}<br>
            Relevance: {node_data['relevance']:.3f}<br>
            Depth: {node_data['depth']}<br>
            <a href='{node_data['url']}' target='_blank'>View on Semantic Scholar</a>
            """
            
            # 라벨 (제목 앞부분만)
            label = node_data['title'][:40] + "..." if len(node_data['title']) > 40 else node_data['title']
            label = f"[{node_data['year']}] {label}"
            
            net.add_node(
                node_id,
                label=label,
                title=title,
                color=color,
                size=size,
                shape="dot"
            )
        
        # 엣지 추가
        for edge in self.G.edges():
            net.add_edge(edge[0], edge[1], width=1, color="#888888")
        
        # HTML 파일 저장
        net.save_graph(output_file)
        print(f"✓ Interactive 그래프 생성 완료: {output_file}")
        print(f"  브라우저에서 {output_file}를 열어보세요!\n")
        
        return output_file
    
    def create_summary_stats(self):
        """네트워크 통계 생성"""
        print("\n" + "="*60)
        print("네트워크 통계")
        print("="*60)
        
        # 기본 통계
        print(f"\n📊 기본 정보:")
        print(f"  총 논문 수: {self.G.number_of_nodes()}")
        print(f"  총 인용 관계: {self.G.number_of_edges()}")
        
        # Depth별 통계
        depth_counts = {}
        for node in self.G.nodes():
            depth = self.G.nodes[node]['depth']
            depth_counts[depth] = depth_counts.get(depth, 0) + 1
        
        print(f"\n📚 Depth별 분포:")
        for depth in sorted(depth_counts.keys()):
            print(f"  Depth {depth}: {depth_counts[depth]}개")
        
        # 인용수 통계
        citations = [self.G.nodes[node]['citations'] for node in self.G.nodes()]
        print(f"\n📈 인용 통계:")
        print(f"  평균 인용수: {sum(citations) / len(citations):.1f}")
        print(f"  최대 인용수: {max(citations)}")
        print(f"  중앙값: {sorted(citations)[len(citations)//2]}")
        
        # 가장 인용수 높은 논문 Top 5
        print(f"\n🏆 인용수 Top 5:")
        sorted_papers = sorted(
            [(node, self.G.nodes[node]) for node in self.G.nodes()],
            key=lambda x: x[1]['citations'],
            reverse=True
        )[:5]
        
        for i, (node_id, node_data) in enumerate(sorted_papers, 1):
            print(f"  {i}. [{node_data['year']}] {node_data['title'][:50]}...")
            print(f"     Citations: {node_data['citations']}, Relevance: {node_data['relevance']:.3f}")
        
        # Relevance 통계
        relevances = [self.G.nodes[node]['relevance'] for node in self.G.nodes()]
        print(f"\n🎯 Relevance 통계:")
        print(f"  평균 relevance: {sum(relevances) / len(relevances):.3f}")
        print(f"  최대 relevance: {max(relevances):.3f}")
        
        # 연도 분포
        years = [self.G.nodes[node]['year'] for node in self.G.nodes() 
                if self.G.nodes[node]['year'] != 'N/A']
        if years:
            print(f"\n📅 연도 분포:")
            print(f"  범위: {min(years)} - {max(years)}")
            
            # 5년 단위로 그룹화
            year_groups = {}
            for year in years:
                group = (year // 5) * 5
                year_groups[group] = year_groups.get(group, 0) + 1
            
            for group in sorted(year_groups.keys()):
                print(f"  {group}-{group+4}: {year_groups[group]}개")
        
        print("="*60 + "\n")


def visualize_from_json(json_file: str):
    """JSON 파일로부터 시각화 생성"""
    visualizer = PaperNetworkVisualizer(json_file)
    
    # 통계 출력
    visualizer.create_summary_stats()
    
    # Interactive 그래프 생성
    html_file = json_file.replace('.json', '_graph.html')
    visualizer.create_interactive_graph(html_file)
    
    return html_file


if __name__ == "__main__":
    import sys
    import os
    
    # ==================== 설정 부분 ====================
    # paper_network_builder.py와 동일한 디렉토리 설정
    OUTPUT_DIR = "./output"  # paper_network_builder.py와 동일하게 설정
    # ==================================================
    
    if len(sys.argv) > 1:
        json_file = sys.argv[1]
    else:
        # 출력 디렉토리에서 가장 최근 JSON 파일 찾기
        import glob
        
        # 먼저 OUTPUT_DIR에서 찾기
        json_pattern = os.path.join(OUTPUT_DIR, "paper_network_*.json")
        json_files = glob.glob(json_pattern)
        
        # OUTPUT_DIR에 없으면 현재 디렉토리에서 찾기
        if not json_files:
            json_files = glob.glob("paper_network_*.json")
        
        if json_files:
            json_file = sorted(json_files)[-1]
            print(f"사용할 JSON 파일: {json_file}\n")
        else:
            print("JSON 파일을 찾을 수 없습니다!")
            print(f"'{OUTPUT_DIR}' 디렉토리 또는 현재 디렉토리에 paper_network_*.json 파일이 있는지 확인하세요.")
            print("사용법: python visualizer.py <json_file>")
            sys.exit(1)
    
    visualize_from_json(json_file)
