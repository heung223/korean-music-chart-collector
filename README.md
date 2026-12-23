# Korean Music Chart Collector

A Python-based data collection pipeline for historical Korean music charts from Melon, designed to support longitudinal research in areas such as historical psychology and cultural change.

## Key Features

- Historical weekly chart collection
- Resumable collection with Parquet checkpoints
- Song ID extraction and missing ID recovery
- Automated data integrity validation
- Rate-limited requests and automatic stops upon access restrictions

## Data Coverage

| Metric | Value |
|---|---:|
| Period | March 1984 – July 2026 |
| Weekly Charts | 2,197 |
| Chart Records | 165,253 |
| Unique Song IDs | 15,107 |

### Chart Sources by Period

| Period | Chart | Ranking Range |
|---|---|---|
| 1984.03.08–2004.11.20 | Music Box Korean Music Chart | Up to 50 |
| 2004.11.22–2017.01.01 | Melon Overall Chart | Top 100 |
| 2017.01.02–2026.07.12 | Melon Domestic Overall Chart | Top 100 |

**Note:** Some songs may require manual lyrics collection from alternative sources such as Boom4u and Bugs due to age verification requirements or other access restrictions.

## Collection Pipeline

Chart Collection → ID Recovery → Lyrics Collection → Data Validation → Dataset Integration

## Tech Stack

Python, Pandas, Requests, BeautifulSoup, Selenium, PyArrow, Jupyter Notebook

## Installation & Usage

Install the required dependencies and run the collection notebook in a Jupyter environment.

```bash
pip install -r requirements.txt
jupyter notebook melon_chart_collector.ipynb
```

Enable the collection stages in order. Historical chart retrieval requires Chrome. Generated files are stored locally under `data/`.

## Data & Copyright

Melon is the primary data source. This repository provides research code and excludes collected chart datasets and copyrighted lyrics.

## License

To be determined.

---

# 한국 음악 차트 수집기

역사심리학, 문화 변화 등의 종단적 연구를 지원하기 위해 개발된 Python 기반 멜론 역대 음악 차트 데이터 수집 파이프라인입니다.

## 주요 기능

- 역대 주간 음악 차트 수집
- Parquet 체크포인트 기반 중단 지점부터 수집 재개
- 곡 ID 추출 및 누락 ID 복원
- 자동화된 데이터 무결성 검증
- 요청 빈도 제한 및 접근 차단 시 자동 중단

## 데이터 범위

| 항목 | 수치 |
|---|---:|
| 수집 기간 | 1984년 3월 – 2026년 7월 |
| 주간 차트 | 2,197주 |
| 차트 기록 | 165,253건 |
| 고유 곡 ID | 15,107개 |

### 시기별 차트 출처

| 기간 | 차트명 | 순위 범위 |
|---|---|---|
| 1984.03.08–2004.11.20 | 뮤직박스 가요 차트 | 최대 50위 |
| 2004.11.22–2017.01.01 | 멜론 종합 차트 | TOP 100 |
| 2017.01.02–2026.07.12 | 멜론 국내종합 차트 | TOP 100 |

**참고:** 일부 곡은 성인 인증 등의 접근 제한으로 인해 Boom4u, 벅스 등의 사이트에서 가사를 수집하는 수작업이 필요할 수 있습니다.

## 수집 과정

차트 수집 → ID 복원 → 가사 수집 → 데이터 검증 → 데이터 통합

## 사용 기술

Python, Pandas, Requests, BeautifulSoup, Selenium, PyArrow, Jupyter Notebook

## 설치 및 실행

필요한 라이브러리를 설치하고 Jupyter 환경에서 수집 노트북을 실행합니다.

```bash
pip install -r requirements.txt
jupyter notebook melon_chart_collector.ipynb
```

각 수집 단계를 순차적으로 활성화합니다. 과거 차트 수집에는 Chrome이 필요하며, 생성된 파일은 `data/`에 로컬 저장됩니다.

## 데이터 및 저작권

주요 데이터 출처는 멜론입니다. 본 저장소는 연구용 코드를 제공하며 수집된 차트 데이터와 가사 원문은 포함하지 않습니다.

## 라이선스

추후 결정.
