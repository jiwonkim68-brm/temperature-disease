from __future__ import annotations

from io import StringIO
from pathlib import Path
import time

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import statsmodels.formula.api as smf
import streamlit as st
from scipy.stats import pearsonr, spearmanr

st.set_page_config(
    page_title="전국 기온과 뇌졸중 입원환자",
    page_icon="🧠",
    layout="wide",
)

START_DATE = "2023-01-01"
END_DATE = "2025-11-30"
HIRA_PATH = Path("data/hira_stroke_monthly_2023_01_2025_11.csv")
API_URL = "https://archive-api.open-meteo.com/v1/archive"

# 17개 시·도의 대표 행정도시 좌표입니다.
REGIONS = {
    "서울": (37.5665, 126.9780),
    "부산": (35.1796, 129.0756),
    "대구": (35.8714, 128.6014),
    "인천": (37.4563, 126.7052),
    "광주": (35.1595, 126.8526),
    "대전": (36.3504, 127.3845),
    "울산": (35.5384, 129.3114),
    "세종": (36.4800, 127.2890),
    "경기(수원)": (37.2636, 127.0286),
    "강원(춘천)": (37.8813, 127.7298),
    "충북(청주)": (36.6424, 127.4890),
    "충남(홍성)": (36.6012, 126.6608),
    "전북(전주)": (35.8242, 127.1480),
    "전남(무안)": (34.9904, 126.4817),
    "경북(안동)": (36.5684, 128.7294),
    "경남(창원)": (35.2285, 128.6811),
    "제주": (33.4996, 126.5312),
}

OUTCOME_LABELS = {
    "hemorrhage_inpatient_sum": "뇌출혈 입원환자 합계(I60+I61+I62)",
    "I60_inpatient": "지주막하출혈 입원환자(I60)",
    "I61_inpatient": "뇌내출혈 입원환자(I61)",
    "I62_inpatient": "기타 비외상성 두개내출혈 입원환자(I62)",
    "I63_inpatient": "뇌경색 입원환자(I63)",
}


def safe_corr(x: pd.Series, y: pd.Series) -> dict[str, float]:
    valid = pd.concat([x, y], axis=1).dropna()
    if len(valid) < 3 or valid.iloc[:, 0].nunique() < 2 or valid.iloc[:, 1].nunique() < 2:
        return {"n": len(valid), "pearson_r": np.nan, "pearson_p": np.nan,
                "spearman_rho": np.nan, "spearman_p": np.nan}
    pr, pp = pearsonr(valid.iloc[:, 0], valid.iloc[:, 1])
    sr, sp = spearmanr(valid.iloc[:, 0], valid.iloc[:, 1])
    return {"n": len(valid), "pearson_r": pr, "pearson_p": pp,
            "spearman_rho": sr, "spearman_p": sp}


@st.cache_data(show_spinner=False)
def load_hira() -> pd.DataFrame:
    if not HIRA_PATH.exists():
        raise FileNotFoundError(f"HIRA 파일을 찾을 수 없습니다: {HIRA_PATH}")
    df = pd.read_csv(HIRA_PATH)
    df["date"] = pd.to_datetime(df["date"])
    df["year_month"] = df["date"].dt.to_period("M").astype(str)
    return df


def request_region_temperature(region: str, latitude: float, longitude: float) -> pd.DataFrame:
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": "temperature_2m_mean,temperature_2m_max,temperature_2m_min",
        "timezone": "Asia/Seoul",
        "models": "era5_land",
    }
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = requests.get(API_URL, params=params, timeout=60)
            response.raise_for_status()
            payload = response.json()
            daily = pd.DataFrame(payload["daily"])
            daily["date"] = pd.to_datetime(daily["time"])
            daily["region"] = region
            daily["latitude"] = latitude
            daily["longitude"] = longitude
            return daily.rename(columns={
                "temperature_2m_mean": "mean_temp_c",
                "temperature_2m_max": "max_temp_c",
                "temperature_2m_min": "min_temp_c",
            })[["date", "region", "latitude", "longitude",
                "mean_temp_c", "max_temp_c", "min_temp_c"]]
        except Exception as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{region} 기온 다운로드 실패: {last_error}")


@st.cache_data(ttl=86400, show_spinner=False)
def download_korea17_temperature() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    frames = []
    for region, (lat, lon) in REGIONS.items():
        frames.append(request_region_temperature(region, lat, lon))

    daily_long = pd.concat(frames, ignore_index=True)
    daily_long["year_month"] = daily_long["date"].dt.to_period("M").astype(str)

    monthly_long = (
        daily_long.groupby(["region", "year_month"], as_index=False)
        .agg(
            mean_temp_c=("mean_temp_c", "mean"),
            mean_max_temp_c=("max_temp_c", "mean"),
            mean_min_temp_c=("min_temp_c", "mean"),
            days=("date", "nunique"),
        )
    )

    national = (
        monthly_long.groupby("year_month", as_index=False)
        .agg(
            national_mean_temp_c=("mean_temp_c", "mean"),
            national_mean_max_temp_c=("mean_max_temp_c", "mean"),
            national_mean_min_temp_c=("mean_min_temp_c", "mean"),
            available_regions=("region", "nunique"),
        )
    )
    national["temp_change_vs_prev_month_c"] = national["national_mean_temp_c"].diff()
    national["temp_change_abs_c"] = national["temp_change_vs_prev_month_c"].abs()

    wide = monthly_long.pivot(index="year_month", columns="region", values="mean_temp_c").reset_index()
    return daily_long, monthly_long, national.merge(wide, on="year_month", how="left")


def merge_data(hira: pd.DataFrame, national_temp: pd.DataFrame) -> pd.DataFrame:
    temp_cols = [
        "national_mean_temp_c", "national_mean_max_temp_c", "national_mean_min_temp_c",
        "temp_change_vs_prev_month_c", "temp_change_abs_c", "available_regions",
    ]
    hira = hira.drop(columns=[c for c in temp_cols if c in hira.columns], errors="ignore")
    merged = hira.merge(national_temp, on="year_month", how="left", validate="one_to_one")
    merged["date"] = pd.to_datetime(merged["date"])
    merged["month_name"] = merged["month"].astype(str) + "월"
    merged["winter_label"] = np.where(merged["winter"].eq(1), "겨울(12~2월)", "비겨울(3~11월)")
    return merged.sort_values("date").reset_index(drop=True)


def fmt_p(value: float) -> str:
    if pd.isna(value):
        return "-"
    return "<0.001" if value < 0.001 else f"{value:.3f}"


st.title("🧠 전국 월평균기온과 뇌졸중 입원환자")
st.caption("2023년 1월~2025년 11월 · HIRA I60–I63 월별 입원자료와 전국 17개 시·도 대표좌표 기온의 탐색적 분석")

with st.expander("연구자료와 지표 정의", expanded=False):
    st.markdown(
        """
- **질병자료:** HIRA 질병 소분류(3단 상병) 통계의 월별 입원 진료인원
- **뇌출혈:** I60(지주막하출혈) + I61(뇌내출혈) + I62(기타 비외상성 두개내출혈)의 단순합
- **뇌경색:** I63
- **기온자료:** Open-Meteo ERA5-Land, 17개 시·도 대표좌표의 일별 기온을 월별로 집계한 뒤 단순평균
- **주의:** I60~I62 합계에는 코드 간 동일 환자의 중복이 있을 수 있습니다. 이 분석은 인과관계나 신규 발생률을 증명하지 않는 탐색적 생태학적 분석입니다.
        """
    )

try:
    hira = load_hira()
except Exception as exc:
    st.error(str(exc))
    st.stop()

with st.spinner("전국 17개 시·도 기온자료를 불러오고 있습니다. 최초 실행에는 약 1분이 걸릴 수 있습니다."):
    try:
        daily_temp, monthly_temp, national_temp = download_korea17_temperature()
        data = merge_data(hira, national_temp)
    except Exception as exc:
        st.error("기온자료 자동 수집에 실패했습니다.")
        st.code(str(exc))
        st.info("잠시 후 새로고침하거나, Streamlit Cloud의 앱 재부팅(Reboot)을 실행해 주세요.")
        st.stop()

if len(data) != 35 or data["national_mean_temp_c"].isna().any():
    st.warning("예상한 35개월 자료가 완전하게 병합되지 않았습니다. 다운로드 결과를 확인하세요.")

with st.sidebar:
    st.header("분석 설정")
    outcome = st.selectbox(
        "분석할 입원환자 지표",
        options=list(OUTCOME_LABELS),
        format_func=lambda x: OUTCOME_LABELS[x],
    )
    show_trend = st.checkbox("시간 추세선 표시", value=True)
    st.divider()
    st.download_button(
        "병합 데이터 CSV 다운로드",
        data=data.to_csv(index=False).encode("utf-8-sig"),
        file_name="HIRA_korea17_temperature_merged_2023_01_2025_11.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.download_button(
        "17개 지역 월별 기온 CSV",
        data=monthly_temp.to_csv(index=False).encode("utf-8-sig"),
        file_name="korea17_monthly_temperature_2023_01_2025_11.csv",
        mime="text/csv",
        use_container_width=True,
    )

selected_label = OUTCOME_LABELS[outcome]
# =========================================================
# 상관분석 및 핵심 지표 계산
# =========================================================

# 기온과 선택한 입원환자 수가 모두 있는 월만 사용합니다.

corr_data = data[
    [
        "national_mean_temp_c",
        outcome,
    ]
].dropna().copy()

# 분석에 사용된 월 수
analysis_months = len(corr_data)

# 겨울과 비겨울의 평균 환자 수를 계산합니다.
winter_mean = data.loc[
    data["winter"].eq(1),
    outcome,
].mean()

nonwinter_mean = data.loc[
    data["winter"].eq(0),
    outcome,
].mean()

# 비겨울 대비 겨울 환자 수 차이를 백분율로 계산합니다.
winter_pct = (
    (winter_mean / nonwinter_mean - 1) * 100
    if pd.notna(nonwinter_mean) and nonwinter_mean != 0
    else np.nan
)

# 상관분석을 계산합니다.
if analysis_months >= 3:
    temperature_values = corr_data[
        "national_mean_temp_c"
    ].astype(float)

    patient_values = corr_data[
        outcome
    ].astype(float)

    # Pearson 상관분석
    pearson_r, pearson_p = pearsonr(
        temperature_values,
        patient_values,
    )

    # Spearman 순위상관분석
    spearman_rho, spearman_p = spearmanr(
        temperature_values,
        patient_values,
    )

    # 단순 선형회귀에서는 R² = Pearson r의 제곱입니다.
    r_squared = pearson_r ** 2

else:
    pearson_r = np.nan
    pearson_p = np.nan
    spearman_rho = np.nan
    spearman_p = np.nan
    r_squared = np.nan


def show_p_value(p_value):
    """p-value를 화면에 보기 쉽게 표시합니다."""
    if pd.isna(p_value):
        return "계산 불가"

    if p_value < 0.001:
        return "<0.001"

    return f"{p_value:.3f}"


# =========================================================
# 첫 번째 줄: 연구 개요 지표
# =========================================================

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "분석 기간",
    f"{analysis_months}개월",
)

c2.metric(
    "평균 전국기온",
    f'{data["national_mean_temp_c"].mean():.1f}℃',
)

c3.metric(
    "Pearson 상관계수",
    f"{pearson_r:.3f}",
    help=f"Pearson p-value = {show_p_value(pearson_p)}",
)

c4.metric(
    "겨울 환자수 차이",
    f"{winter_pct:+.1f}%" if pd.notna(winter_pct) else "계산 불가",
    help="비겨울 평균 환자 수 대비 겨울 평균 환자 수의 차이",
)


# =========================================================
# 두 번째 줄: 논문형 상관분석 지표
# =========================================================

st.markdown("#### 상관분석 핵심 결과")

r1, r2, r3, r4 = st.columns(4)

r1.metric(
    "Pearson r",
    f"{pearson_r:.3f}",
    help="두 변수 사이의 선형관계를 나타냅니다.",
)

r2.metric(
    "Pearson p-value",
    show_p_value(pearson_p),
    help="일반적으로 p<0.05이면 통계적으로 유의하다고 판단합니다.",
)

r3.metric(
    "Spearman ρ",
    f"{spearman_rho:.3f}",
    help="자료의 순위를 이용해 단조 관계를 평가합니다.",
)

r4.metric(
    "단순회귀 R²",
    f"{r_squared:.3f}",
    help="기온이 환자 수 변동을 설명하는 비율입니다.",
)

# Spearman p-value를 별도로 알려줍니다.
st.caption(
    f"Spearman p-value: {show_p_value(spearman_p)} · "
    f"분석 자료: {analysis_months}개월"
)

st.subheader("1. 월별 기온과 입원환자 추이")
fig = go.Figure()
fig.add_trace(go.Scatter(
    x=data["date"], y=data["national_mean_temp_c"],
    name="전국 대표 월평균기온(℃)", mode="lines+markers", yaxis="y1",
))
fig.add_trace(go.Scatter(
    x=data["date"], y=data[outcome],
    name=selected_label, mode="lines+markers", yaxis="y2",
))
fig.update_layout(
    height=500,
    hovermode="x unified",
    xaxis_title="진료월",
    yaxis=dict(title="평균기온(℃)"),
    yaxis2=dict(title="입원 진료인원", overlaying="y", side="right", showgrid=False),
    legend=dict(orientation="h", y=1.08),
    margin=dict(t=60),
)
st.plotly_chart(fig, use_container_width=True)

# =========================================================
# 2. 월별 전국 17개 시·도 기온 지도
# =========================================================
st.subheader("2. 월별 전국 17개 시·도 기온 지도")

available_months = sorted(
    monthly_temp["year_month"]
    .dropna()
    .astype(str)
    .unique()
)

selected_map_month = st.selectbox(
    "지도에서 확인할 월을 선택하세요",
    options=available_months,
    index=len(available_months) - 1,
)

selected_temperature = monthly_temp[
    monthly_temp["year_month"].astype(str).eq(selected_map_month)
].copy()

coordinates = pd.DataFrame(
    [
        {
            "region": region,
            "latitude": latitude,
            "longitude": longitude,
        }
        for region, (latitude, longitude) in REGIONS.items()
    ]
)

selected_temperature = selected_temperature.merge(
    coordinates,
    on="region",
    how="left",
    validate="one_to_one",
)

selected_temperature["marker_size"] = (
    selected_temperature["mean_temp_c"]
    - selected_temperature["mean_temp_c"].min()
    + 1
)

map_figure = px.scatter_map(
    selected_temperature,
    lat="latitude",
    lon="longitude",
    color="mean_temp_c",
    size="marker_size",
    size_max=28,
    hover_name="region",
    hover_data={
        "mean_temp_c": ":.1f",
        "mean_max_temp_c": ":.1f",
        "mean_min_temp_c": ":.1f",
        "marker_size": False,
        "latitude": False,
        "longitude": False,
    },
    zoom=5.4,
    center={"lat": 36.2, "lon": 127.8},
    height=620,
    labels={
        "mean_temp_c": "월평균기온(℃)",
        "mean_max_temp_c": "일최고기온 월평균(℃)",
        "mean_min_temp_c": "일최저기온 월평균(℃)",
    },
)

map_figure.update_layout(
    map_style="open-street-map",
    margin={"r": 0, "t": 45, "l": 0, "b": 0},
    title=f"{selected_map_month} 전국 17개 대표도시 월평균기온",
)

st.plotly_chart(map_figure, use_container_width=True)

with st.expander("지도 해석 방법"):
    st.markdown(
        """
- 원의 위치는 각 시·도 대표도시입니다.
- 원의 색은 월평균기온을 나타냅니다.
- 원 위에 마우스를 올리면 지역명과 평균·최고·최저기온을 확인할 수 있습니다.
- 이 지도는 행정구역 전체의 면적평균이 아니라 대표좌표의 기온을 보여줍니다.
        """
    )

st.subheader("3. 기온과 입원환자수의 상관관계")
scatter = px.scatter(
    data,
    x="national_mean_temp_c",
    y=outcome,
    hover_data=["year_month", "season"],
    trendline="ols" if show_trend else None,
    labels={"national_mean_temp_c": "전국 대표 월평균기온(℃)", outcome: selected_label},
)
scatter.update_layout(height=470)

st.plotly_chart(
    scatter,
    use_container_width=True,
    key=f"scatter_chart_{outcome}",
)

st.subheader("4. 계절성 분석")
season_order = ["봄", "여름", "가을", "겨울"]
season_summary = (
    data.groupby("season", as_index=False)
    .agg(
        월수=(outcome, "count"),
        평균기온=("national_mean_temp_c", "mean"),
        평균환자수=(outcome, "mean"),
        표준편차=(outcome, "std"),
        최소=(outcome, "min"),
        최대=(outcome, "max"),
    )
)
season_summary["season"] = pd.Categorical(season_summary["season"], categories=season_order, ordered=True)
season_summary = season_summary.sort_values("season")

left, right = st.columns([1.2, 1])
with left:
    season_fig = px.bar(
        season_summary,
        x="season", y="평균환자수",
        error_y="표준편차",
        labels={"season": "계절", "평균환자수": f"월평균 {selected_label}"},
    )
    season_fig.update_layout(height=420)
    st.plotly_chart(season_fig, use_container_width=True)

# =========================================================
# 전체 평균 대비 계절별 환자 수 증감률
# =========================================================

# 계절 순서를 고정합니다.
season_order = ["봄", "여름", "가을", "겨울"]

# 선택된 질환의 전체 월평균 환자 수를 계산합니다.
overall_patient_mean = data[outcome].mean()

# 계절별 평균 환자 수를 계산합니다.
season_difference = (
    data.groupby("season", as_index=False)
    .agg(
        평균환자수=(outcome, "mean"),
        표준편차=(outcome, "std"),
        월수=(outcome, "count"),
    )
)

season_difference["season"] = pd.Categorical(
    season_difference["season"],
    categories=season_order,
    ordered=True,
)

season_difference = season_difference.sort_values("season")

# 전체 평균과 비교한 증감률을 계산합니다.
season_difference["전체평균대비증감률"] = (
    (
        season_difference["평균환자수"]
        / overall_patient_mean
        - 1
    )
    * 100
)

st.markdown("#### 전체 월평균 대비 계절별 입원환자 증감률")

season_percent_fig = px.bar(
    season_difference,
    x="season",
    y="전체평균대비증감률",
    text="전체평균대비증감률",
    labels={
        "season": "계절",
        "전체평균대비증감률": "전체 평균 대비 증감률(%)",
    },
    title=f"전체 평균 대비 계절별 {selected_label} 증감률",
    category_orders={
        "season": season_order,
    },
    height=430,
)

season_percent_fig.update_traces(
    texttemplate="%{text:+.1f}%",
    textposition="outside",
    hovertemplate=(
        "계절: %{x}<br>"
        "전체 평균 대비: %{y:+.2f}%"
        "<extra></extra>"
    ),
)

season_percent_fig.add_hline(
    y=0,
    line_dash="dash",
    annotation_text="전체 월평균",
    annotation_position="top left",
)

season_percent_fig.update_layout(
    yaxis_title="전체 월평균 대비 증감률(%)",
    xaxis_title="계절",
    margin={
        "l": 20,
        "r": 20,
        "t": 70,
        "b": 20,
    },
)

st.plotly_chart(
    season_percent_fig,
    use_container_width=True,
    key=f"season_percent_chart_{outcome}",
)

with st.expander("계절별 증감률 그래프 해석 방법"):
    st.markdown(
        """
- **0% 선**은 전체 35개월의 평균 입원환자 수입니다.
- 막대가 0%보다 높으면 전체 평균보다 환자가 많은 계절입니다.
- 막대가 0%보다 낮으면 전체 평균보다 환자가 적은 계절입니다.
- 이 그래프는 차이를 보기 쉽게 백분율로 표현한 것이며, 실제 환자 수 자체가 크게 차이 난다는 의미는 아닙니다.
- 계절별 차이가 통계적으로 유의한지는 별도의 검정이 필요합니다.
        """
    )
with right:
    st.dataframe(
        season_summary.rename(columns={"season": "계절"}).style.format({
            "평균기온": "{:.1f}", "평균환자수": "{:,.1f}", "표준편차": "{:,.1f}",
            "최소": "{:,.0f}", "최대": "{:,.0f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

st.subheader("5. 탐색적 회귀분석")
# 월 고정효과를 넣으면 계절성과 기온의 공선성이 매우 커질 수 있으므로 두 모형을 나란히 제시합니다.
reg_data = data[[outcome, "national_mean_temp_c", "temp_change_abs_c", "time_index", "month"]].dropna().copy()
model1 = smf.ols(f"{outcome} ~ national_mean_temp_c + time_index", data=reg_data).fit(cov_type="HC3")
model2 = smf.ols(f"{outcome} ~ national_mean_temp_c + temp_change_abs_c + time_index + C(month)", data=reg_data).fit(cov_type="HC3")

rows = []
for name, model in [("모형 1: 기온+시간추세", model1), ("모형 2: 기온변화+월 고정효과", model2)]:
    for term in ["national_mean_temp_c", "temp_change_abs_c", "time_index"]:
        if term in model.params:
            rows.append({
                "모형": name,
                "변수": term,
                "회귀계수": model.params[term],
                "표준오차": model.bse[term],
                "p값": model.pvalues[term],
                "95% CI 하한": model.conf_int().loc[term, 0],
                "95% CI 상한": model.conf_int().loc[term, 1],
                "수정 R²": model.rsquared_adj,
            })
reg_results = pd.DataFrame(rows)
st.dataframe(
    reg_results.style.format({
        "회귀계수": "{:,.2f}", "표준오차": "{:,.2f}", "p값": "{:.4f}",
        "95% CI 하한": "{:,.2f}", "95% CI 상한": "{:,.2f}", "수정 R²": "{:.3f}",
    }),
    use_container_width=True,
    hide_index=True,
)

with st.expander("회귀분석 해석 시 주의사항"):
    st.markdown(
        """
- 회귀계수는 다른 모형 변수들이 일정할 때 기온 1℃ 변화와 월별 입원 진료인원의 평균적 차이를 의미합니다.
- 관찰기간이 35개월로 짧고 월별 자료이므로 통계적 검정력과 일반화 가능성이 제한됩니다.
- 월 고정효과와 기온은 계절적으로 강하게 연관되어 공선성이 생길 수 있습니다.
- 보다 엄밀한 연구에는 지역별 환자자료, 인구분모, 미세먼지·습도·기압, 연휴 및 감염병 유행 등의 보정이 필요합니다.
        """
    )

st.subheader("6. 분석용 데이터 확인")
show_cols = [
    "year_month", "season", "national_mean_temp_c", "temp_change_vs_prev_month_c",
    "I60_inpatient", "I61_inpatient", "I62_inpatient", "I63_inpatient",
    "hemorrhage_inpatient_sum",
]
st.dataframe(data[show_cols], use_container_width=True, hide_index=True)

st.caption("자료 출처: 건강보험심사평가원(HIRA) 공개통계 및 Open-Meteo Historical Weather API(ERA5-Land).")
