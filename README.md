# 전국 기온과 뇌졸중 입원환자 Streamlit 앱

2023년 1월부터 2025년 11월까지의 HIRA I60–I63 월별 입원 진료인원과 전국 17개 시·도 대표좌표의 월평균기온을 병합해 탐색적으로 분석하는 Streamlit 앱입니다.

## 주요 기능

- 전국 17개 시·도 대표좌표의 ERA5-Land 일별 기온 자동 수집
- 월별 전국 대표 평균기온 산출
- HIRA I60, I61, I62, I63 월별 입원 진료인원과 `year_month` 기준 병합
- 월별 시계열 그래프
- Pearson 및 Spearman 상관분석
- 계절별 환자수 비교
- OLS 회귀분석
- 병합 CSV 다운로드

## 저장소 구조

```text
korea-stroke-temperature-streamlit/
├─ app.py
├─ requirements.txt
├─ README.md
├─ .streamlit/
│  └─ config.toml
└─ data/
   └─ hira_stroke_monthly_2023_01_2025_11.csv
```

## GitHub에 올리는 방법

1. GitHub에서 새 Public 저장소를 만듭니다.
2. `Add file` → `Upload files`를 누릅니다.
3. 이 폴더 안의 파일과 폴더를 모두 업로드합니다.
4. `Commit changes`를 누릅니다.

## Streamlit Community Cloud 배포

1. `https://share.streamlit.io`에 GitHub 계정으로 로그인합니다.
2. `Create app`을 누릅니다.
3. 업로드한 저장소를 선택합니다.
4. Main file path에 `app.py`를 입력합니다.
5. `Deploy`를 누릅니다.

최초 실행 시 Open-Meteo에서 17개 지역 기온을 받아오므로 약 1분 정도 걸릴 수 있습니다. 이후에는 Streamlit 캐시를 사용합니다.

## 분석상 주의사항

- I60+I61+I62 합계에는 상병코드 간 동일 환자 중복이 있을 수 있습니다.
- HIRA 공개통계의 월별 진료인원은 신규 발병자 수 또는 발생률과 동일하지 않습니다.
- 전국 대표기온은 기상청 공식 전국 평균이 아니라 17개 대표좌표의 산술평균입니다.
- 본 앱은 탐색적 생태학적 분석용이며 인과관계를 입증하지 않습니다.

## 자료 출처

- HIRA 보건의료빅데이터개방시스템: https://opendata.hira.or.kr
- Open-Meteo Historical Weather API: https://open-meteo.com/en/docs/historical-weather-api
