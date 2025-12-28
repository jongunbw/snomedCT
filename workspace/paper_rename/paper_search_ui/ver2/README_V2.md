# TOF-MRA 논문 네트워크 분석 도구 (Streamlit GUI) - 업데이트

## 🆕 새로운 기능

### 1️⃣ 논문 검색 기능
- **제목/키워드로 논문 검색**
- Semantic Scholar API 통합
- 검색 결과에서 체크박스로 선택
- 선택한 논문의 DOI를 자동으로 입력창에 추가

### 2️⃣ 네트워크 그래프 시각화
- **인터랙티브 그래프** (업로드하신 HTML 스타일)
- 논문 간 인용 관계를 시각적으로 표시
- 드래그로 이동, 스크롤로 확대/축소
- Depth별 색상 구분

### 3️⃣ 커스텀 키워드 설정
- **Relevance Score 계산용 키워드 커스터마이징**
- Core, Method, Morphology 카테고리별 설정
- 기본값 제공 + 자유롭게 수정 가능
- 실시간 적용

---

## 🚀 빠른 시작

### 설치
```bash
pip install streamlit requests pandas openpyxl networkx pyvis
```

### 실행
```bash
streamlit run streamlit_app.py
```

---

## 📖 사용 방법

### 방법 1: 논문 검색으로 시작 (추천)

1. **사이드바 → "🔍 논문 검색" 탭**
2. 검색어 입력 (예: "TOF-MRA vessel segmentation deep learning")
3. **🔎 검색** 버튼 클릭
4. 검색 결과에서 원하는 논문 체크박스 선택
5. **✅ 선택한 논문 추가** 버튼 클릭
6. → DOI가 자동으로 입력됨!

### 방법 2: DOI 직접 입력

1. **사이드바 → "📝 논문 입력" 탭**
2. DOI를 한 줄에 하나씩 입력
```
10.3389/frai.2020.552258
10.3389/fnins.2020.592352
```

### 키워드 커스터마이징 (선택사항)

1. **사이드바 → "🎯 키워드 설정" 탭**
2. 세 가지 카테고리의 키워드 수정:
   - **Core Keywords** (40% 가중치): 핵심 주제
   - **Method Keywords** (30% 가중치): 방법론
   - **Morphology Keywords** (30% 가중치): 형태학

**기본 키워드:**
```
Core: TOF-MRA, TOF MRA, time-of-flight, cerebrovascular, 
      brain vessel, vessel segmentation, intracranial

Method: deep learning, U-Net, CNN, neural network, 
        segmentation, VMTK, centerline, extraction

Morphology: morphology, tortuosity, aging, diameter, 
            bifurcation, circle of willis, CoW
```

3. 쉼표로 구분하여 키워드 입력
4. **💾 키워드 저장** 클릭
5. **🔄 기본값 복원** 으로 초기화 가능

### 분석 시작

1. **사이드바 하단 → 🔧 탐색 깊이 설정**
   - Depth 1: 10 (각 논문의 상위 10개 references)
   - Depth 2: 5 (각 Depth 1 논문의 상위 5개)

2. **🚀 분석 시작** 버튼 클릭

3. 진행 상황 실시간 확인 (20-30분 소요)

### 결과 확인

**세 가지 탭으로 결과 표시:**

#### 📋 논문 목록
- 인터랙티브 테이블
- 정렬/필터/검색 기능
- PDF 링크 (Sci-Hub)
- CSV/JSON 다운로드

#### 🌐 네트워크 그래프
- 논문 간 인용 관계 시각화
- 색상 코드:
  - 🔴 빨강: Depth 0 (기준 논문)
  - 🔵 청록: Depth 1
  - 🟢 연한 청록: Depth 2
- 노드 크기: Relevance Score에 비례
- 마우스 오버: 논문 상세 정보

#### 📖 상세보기
- 논문 선택 → 초록 전문
- DOI, PDF, Semantic Scholar 링크
- 개인 메모 작성/저장

---

## 🎨 화면 구성

```
┌─────────────────────────────────────────────────────────┐
│  사이드바 (탭)              │  메인 화면 (탭)            │
│  ─────────────────         │  ───────────────          │
│  [📝 논문입력]              │  [📋 논문목록]            │
│  [🔍 논문검색]              │  [🌐 네트워크그래프]       │
│  [🎯 키워드설정]            │  [📖 상세보기]            │
│                             │                           │
│  1. DOI 직접 입력 또는      │  통계 요약                │
│  2. 검색해서 선택           │  필터/정렬/검색           │
│                             │  인터랙티브 테이블        │
│  키워드 커스터마이징        │                           │
│  - Core (40%)               │  또는                     │
│  - Method (30%)             │                           │
│  - Morphology (30%)         │  인터랙티브 그래프        │
│                             │  (드래그/줌 가능)         │
│  Depth 설정                 │                           │
│  출력 폴더                  │  또는                     │
│                             │                           │
│  [🚀 분석 시작]            │  논문 상세 + 메모         │
└─────────────────────────────────────────────────────────┘
```

---

## 💡 사용 팁

### 논문 검색 활용
- **넓게 검색**: "cerebrovascular segmentation"
- **좁게 검색**: "TOF-MRA deep learning U-Net 2020"
- **저자 검색**: "Livne cerebrovascular"

### 키워드 커스터마이징 전략

**케이스 1: 특정 방법론 중심**
```
Method Keywords: 
transformer, attention, graph neural network, 
self-supervised, contrastive learning
```

**케이스 2: 특정 질병 중심**
```
Morphology Keywords:
aneurysm, stroke, hemorrhage, ischemia, 
stenosis, malformation
```

**케이스 3: 특정 영상 기법 중심**
```
Core Keywords:
7T MRI, ultra-high field, ASL, PWI, 
perfusion, DTI, tractography
```

### 그래프 활용
- **줌 인**: 특정 논문군 자세히 보기
- **색상**: Depth별로 논문 추적
- **크기**: Relevance 높은 논문 우선 확인

---

## 📊 예시 워크플로우

### 시나리오: "뇌혈관 aging 연구 시작"

1. **논문 검색**
   ```
   검색어: cerebrovascular aging TOF-MRA
   → 3-5개 핵심 논문 선택
   ```

2. **키워드 커스터마이징**
   ```
   Morphology Keywords 추가:
   vascular remodeling, white matter hyperintensity,
   cognitive decline, dementia
   ```

3. **분석 실행**
   ```
   Depth 1: 10
   Depth 2: 5
   → 약 50-60개 관련 논문 수집
   ```

4. **결과 확인**
   - 그래프에서 주요 연구 흐름 파악
   - Relevance > 0.7 논문만 필터링
   - 최신 논문 (2020-2025) 중점 검토

5. **메모 작성**
   - "읽음", "중요", "나중에" 태그
   - 각 논문의 핵심 기여 메모

---

## 🔧 문제 해결

### 논문 검색이 안 됨
- 인터넷 연결 확인
- 검색어를 더 구체적으로 (또는 더 일반적으로)
- Semantic Scholar API 상태 확인

### 그래프가 표시 안 됨
- `visualizer.py` 파일 확인
- `pyvis` 패키지 설치 확인: `pip install pyvis`
- output 폴더에 쓰기 권한 확인

### 키워드가 적용 안 됨
- **💾 키워드 저장** 버튼 꼭 클릭
- 저장 후 **새로 분석 시작**해야 적용

### 메모가 사라짐
- 세션 종료 시 메모 삭제됨
- **반드시 JSON 다운로드**로 백업
- 또는 output 폴더의 JSON 파일에 저장됨

---

## 🆚 기능 비교

| 기능 | 이전 버전 | 현재 버전 |
|------|-----------|-----------|
| 논문 입력 | DOI 수동 입력 | ✅ 검색 + 선택 |
| 키워드 | 고정됨 | ✅ 커스터마이징 |
| 시각화 | 별도 실행 필요 | ✅ 앱 내 통합 |
| 그래프 | HTML 파일만 | ✅ 실시간 표시 |
| 탭 구조 | 단일 화면 | ✅ 3개 탭 |

---

## 📦 파일 구조

```
project/
├── streamlit_app.py          # 메인 GUI (업데이트됨)
├── paper_network_builder.py  # 논문 수집 (None 처리 강화)
├── visualizer.py              # 그래프 시각화
├── requirements.txt           # 패키지 목록
└── output/                    # 결과 저장
    ├── TOF_MRA_Literature_Map_*.xlsx
    ├── paper_network_*.json
    └── *_graph.html           # 그래프 파일
```

---

## 🎯 다음 단계

### 추가 기능 아이디어
1. **북마크 시스템**: 중요 논문 별도 저장
2. **Abstract 번역**: Papago/DeepL API 연동
3. **인용 맥락**: 어떤 부분에서 인용되었는지
4. **Export to Notion**: Notion 데이터베이스 연동
5. **템플릿**: 분야별 키워드 프리셋

---

## ⚠️ 주의사항

1. **API Rate Limit**: 너무 많은 논문 동시 검색 금지
2. **시간**: Depth 높이면 시간 많이 소요
3. **메모**: JSON 다운로드로 반드시 백업
4. **키워드**: 저장 버튼 꼭 클릭

---

## 📝 업데이트 내역

### v2.0 (2024-12-21)
- ✅ 논문 검색 기능 추가
- ✅ 네트워크 그래프 시각화 통합
- ✅ 키워드 커스터마이징 기능
- ✅ 탭 구조로 UI 개선
- ✅ None 에러 처리 강화

### v1.0 (이전)
- 기본 논문 네트워크 구축
- 테이블 표시
- 필터/정렬/검색

---

## 👤 작성자
Jong un - 뇌혈관 영상 분석 연구

궁금한 점이 있으시면 언제든 물어보세요! 🚀
