# Korean Music Chart Collector

Python notebooks for collecting historical weekly charts and song information from Melon. I wrote them for longitudinal research in areas such as historical psychology and cultural change.

## What It Does

- Historical weekly chart collection
- Saves progress in Parquet files so collection can resume after an interruption
- Finds song IDs and fills in missing IDs
- Checks the collected data for missing or inconsistent records
- Spaces out requests and stops when access is restricted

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

Some lyrics cannot be collected because of age verification or other access restrictions. These songs may need to be looked up manually on sites such as Boom4u or Bugs.

## Collection Steps

Chart Collection → ID Recovery → Lyrics Collection → Data Validation → Dataset Integration

## Built With

Python, Pandas, Requests, BeautifulSoup, Selenium, PyArrow, Jupyter Notebook

## Installation & Usage

Install the required dependencies and run the collection notebook in a Jupyter environment.

```bash
pip install -r requirements.txt
jupyter notebook melon_chart_collector.ipynb
```

Run the collection stages in order. Chrome is needed to retrieve historical charts. Results are saved to `data/` on your computer.

## Data & Copyright

The data comes primarily from Melon. This repository contains the collection code. Chart datasets and lyrics are not included.

## License

To be determined.

---

# 한국 음악 차트 수집기

멜론의 역대 주간 차트와 곡 정보를 수집하는 Python 노트북입니다. 역사심리학, 문화 변화 등 시간에 따른 변화를 살펴보는 연구에 사용하려고 만들었습니다.

## 주요 기능

- 역대 주간 음악 차트 수집
- 진행 상황을 Parquet 파일에 저장하고 중단된 지점부터 다시 수집
- 곡 ID 추출 및 빠진 ID 보완
- 수집 결과의 누락이나 불일치 확인
- 요청 사이에 간격을 두고 접근이 제한되면 수집 중단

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

일부 곡은 성인 인증 등의 이유로 가사가 수집되지 않습니다. 이런 곡은 Boom4u나 벅스 등의 사이트에서 직접 확인하는 수작업이 필요할 수 있습니다.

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

수집 단계를 순서대로 실행하면 됩니다. 과거 차트를 가져오려면 Chrome이 필요합니다. 결과 파일은 컴퓨터의 `data/` 폴더에 저장됩니다.

## 데이터 및 저작권

데이터는 주로 멜론에서 가져옵니다. 저장소에는 수집 코드만 올렸으며, 차트 데이터와 가사 원문은 포함하지 않았습니다.

## 라이선스

추후 결정.
