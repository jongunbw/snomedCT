# TOF-MRA 논문 네트워크 분석 도구 (Streamlit GUI)

여러 논문을 통합 분석하여 관련 논문 네트워크를 구축하는 Streamlit 기반 웹 앱입니다.

## 🚀 빠른 시작

### 1. 설치

```bash
# 필요한 패키지 설치
pip install streamlit requests pandas openpyxl networkx pyvis
```

### 2. 실행

```bash
# Streamlit 앱 실행
streamlit run streamlit_app.py
```

브라우저가 자동으로 열리며 `http://localhost:8501`에서 앱이 실행됩니다.

### 3. 사용 방법

1. **사이드바에서 DOI 입력**
   ```
   10.3389/frai.2020.552258
   10.3389/fnins.2020.592352
   10.3389/fnins.2019.00097
   ```

2. **설정 조정**
   - Depth 1 Limit: 10 (기본값)
   - Depth 2 Limit: 5 (기본값)
   - 출력 디렉토리: ./output

3. **분석 시작** 버튼 클릭

4. **결과 확인**
   - 테이블에서 논문 목록 확인
   - 필터/정렬/검색 기능 사용
   - 논문 상세보기로 초록, PDF 링크 확인
   - 메모 작성 가능

5. **다운로드**
   - CSV 또는 JSON으로 저장
   - 엑셀은 output 폴더에 자동 저장

## 📋 주요 기능

### ✅ 여러 논문 통합 처리
- 여러 DOI를 입력하면 하나의 네트워크로 통합
- 중복 논문 자동 제거
- 모든 논문의 references를 relevance score 기준으로 선택

### ✅ 인터랙티브 테이블
- **정렬**: 모든 컬럼 클릭으로 정렬 가능
- **필터**: Depth, 연도, Relevance score로 필터링
- **검색**: 제목/저자 텍스트 검색
- **PDF 링크**: Sci-Hub 링크 자동 생성

### ✅ 논문 상세보기
- 초록 전문 표시
- DOI, Semantic Scholar, PDF 링크
- 개인 메모 작성/저장 가능

### ✅ 실시간 진행 상황
- 수집 중인 논문 실시간 표시
- 진행률 바로 진행도 확인

### ✅ 다운로드 옵션
- CSV: 필터링된 결과만 다운로드
- JSON: 전체 네트워크 데이터 + 메모
- Excel: output 폴더에 자동 저장

## 🎨 화면 구성

```
┌─────────────────────────────────────────────────────────┐
│  사이드바                     │  메인 화면                │
│  ─────────────────           │  ───────────────         │
│  ⚙️ 설정                      │  📊 분석 결과             │
│                               │                          │
│  1️⃣ 논문 DOI 입력             │  통계 요약                │
│  [텍스트 영역]                │  [논문수/Depth별 통계]    │
│                               │                          │
│  2️⃣ 탐색 깊이 설정            │  🔍 필터 및 검색          │
│  Depth 1: [10]                │  [Depth/연도/Relevance]  │
│  Depth 2: [5]                 │                          │
│                               │  📋 논문 목록             │
│  3️⃣ 출력 디렉토리              │  [인터랙티브 테이블]      │
│  [./output]                   │                          │
│                               │  📖 논문 상세보기          │
│  [🚀 분석 시작]               │  [초록/링크/메모]         │
│                               │                          │
│                               │  📥 결과 다운로드          │
│                               │  [CSV/JSON/Excel]        │
└─────────────────────────────────────────────────────────┘
```

## 💡 사용 팁

### Depth 설정
- **빠른 탐색**: Depth 1 = 5, Depth 2 = 3
- **균형**: Depth 1 = 10, Depth 2 = 5 (기본값)
- **심층 분석**: Depth 1 = 20, Depth 2 = 10

### 예상 소요 시간
- 논문 1개, Depth 1=10, Depth 2=5: ~10분
- 논문 3개, Depth 1=10, Depth 2=5: ~20-30분
- 논문 5개, Depth 1=10, Depth 2=5: ~40-50분

### 필터링 활용
1. **고품질 논문만**: Relevance > 0.7
2. **최신 논문**: 연도 2020-2025
3. **영향력 있는 논문**: 정렬을 '인용수'로 설정

### 메모 기능
- 각 논문에 개인 메모 작성 가능
- "읽음", "중요", "나중에" 등 태그로 활용
- JSON 다운로드 시 메모도 함께 저장

## 📁 파일 구조

```
project/
├── streamlit_app.py          # Streamlit GUI 메인 파일
├── paper_network_builder.py  # 논문 수집 로직
├── visualizer.py              # 그래프 시각화 (선택사항)
├── requirements.txt           # 필요한 패키지
└── output/                    # 결과 파일 저장 폴더
    ├── TOF_MRA_Literature_Map_YYYYMMDD_HHMMSS.xlsx
    └── paper_network_YYYYMMDD_HHMMSS.json
```

## 🔧 설정 파일

Streamlit 설정을 커스터마이징하려면 `.streamlit/config.toml` 생성:

```toml
[theme]
primaryColor = "#4ECDC4"
backgroundColor = "#FFFFFF"
secondaryBackgroundColor = "#F0F2F6"
textColor = "#262730"
font = "sans serif"

[server]
headless = true
port = 8501
```

## 🐛 문제 해결

### 포트가 이미 사용 중
```bash
streamlit run streamlit_app.py --server.port 8502
```

### 브라우저가 자동으로 열리지 않음
```bash
streamlit run streamlit_app.py --server.headless false
```

### API Rate Limit 에러
- 코드에 이미 1초 지연 포함
- 더 보수적으로 하려면 `time.sleep(2)` 로 변경

### 메모리 부족
- Depth Limit을 낮추세요
- 한번에 처리하는 논문 수를 줄이세요

## 📊 데이터 형식

### CSV 출력
```
depth,title,authors,year,journal,citations,relevance_score,doi,url
0,BRAVE-NET...,Livne M. et al.,2020,Frontiers,156,0.95,...
```

### JSON 출력
```json
{
  "papers": {
    "paper_id": {
      "title": "...",
      "authors": "...",
      ...
    }
  },
  "edges": [...],
  "notes": {
    "paper_id": "내 메모 내용"
  }
}
```

## ⚠️ 주의사항

1. **API 사용량**: Semantic Scholar API는 무료지만 rate limit 있음
2. **시간**: 논문이 많을수록 시간이 오래 걸림
3. **메모**: 세션이 종료되면 메모는 사라짐 (JSON 다운로드로 백업)
4. **Sci-Hub**: PDF 링크는 Sci-Hub 사용 (접속 불가할 수 있음)

## 🔄 업데이트

### 최신 버전 받기
```bash
git pull origin main
pip install -r requirements.txt --upgrade
```

## 📝 라이센스

MIT License

## 👤 작성자

Jong un - 뇌혈관 영상 분석 연구

## 🙏 도움이 필요하신가요?

문제가 발생하면:
1. 터미널의 에러 메시지 확인
2. Streamlit 로그 확인 (우측 상단 메뉴)
3. 브라우저 콘솔 확인 (F12)
