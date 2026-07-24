from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="전국 응급의료센터 분포도",
    page_icon="🏥",
    layout="wide",
)

st.title("🏥 전국 응급의료센터 분포도")
st.error(
    "🚨 뇌졸중 의심 증상이 지금 나타나고 있다면 "
    "이 지도를 보면서 병원을 고르지 말고 즉시 119에 전화하십시오."
)
st.caption(
    "이 지도는 지역별 응급의료기관 분포를 알아보기 위한 교육용 자료입니다. "
    "실시간 진료 가능 여부나 환자 수용 여부를 의미하지 않습니다."
)

REGION_COORDINATES = pd.DataFrame(
    [
        ["서울", 37.5665, 126.9780], ["부산", 35.1796, 129.0756],
        ["대구", 35.8714, 128.6014], ["인천", 37.4563, 126.7052],
        ["광주", 35.1595, 126.8526], ["대전", 36.3504, 127.3845],
        ["울산", 35.5384, 129.3114], ["세종", 36.4800, 127.2890],
        ["경기", 37.2636, 127.0286], ["강원", 37.8813, 127.7298],
        ["충북", 36.6424, 127.4890], ["충남", 36.6012, 126.6608],
        ["전북", 35.8242, 127.1480], ["전남", 34.9904, 126.4817],
        ["경북", 36.5684, 128.7294], ["경남", 35.2285, 128.6811],
        ["제주", 33.4996, 126.5312],
    ],
    columns=["시도_표준", "latitude", "longitude"],
)


def normalize_region_name(region_name: object) -> str:
    """'서울 Seoul', '서울특별시' 등을 '서울'처럼 통일합니다."""
    region_text = str(region_name).strip()
    if not region_text:
        return region_text

    region_text = region_text.split()[0]

    mapping = {
        "서울": "서울", "서울특별시": "서울",
        "부산": "부산", "부산광역시": "부산",
        "대구": "대구", "대구광역시": "대구",
        "인천": "인천", "인천광역시": "인천",
        "광주": "광주", "광주광역시": "광주",
        "대전": "대전", "대전광역시": "대전",
        "울산": "울산", "울산광역시": "울산",
        "세종": "세종", "세종특별자치시": "세종",
        "경기": "경기", "경기도": "경기",
        "강원": "강원", "강원도": "강원", "강원특별자치도": "강원",
        "충북": "충북", "충청북도": "충북",
        "충남": "충남", "충청남도": "충남",
        "전북": "전북", "전라북도": "전북", "전북특별자치도": "전북",
        "전남": "전남", "전라남도": "전남",
        "경북": "경북", "경상북도": "경북",
        "경남": "경남", "경상남도": "경남",
        "제주": "제주", "제주특별자치도": "제주",
    }
    return mapping.get(region_text, region_text)


DATA_FILE = Path("data/보건복지부_응급의료기관 수_시도별_20241231.csv")


@st.cache_data
def load_emergency_center_data() -> pd.DataFrame:
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {DATA_FILE}")

    last_error = None
    for encoding in ["utf-8-sig", "cp949", "euc-kr", "utf-8"]:
        try:
            return pd.read_csv(DATA_FILE, encoding=encoding)
        except UnicodeDecodeError as error:
            last_error = error

    raise last_error


try:
    emergency_data = load_emergency_center_data()
except FileNotFoundError as error:
    st.error("응급의료센터 CSV 파일을 찾을 수 없습니다.")
    st.code(str(DATA_FILE))
    st.exception(error)
    st.stop()
except Exception as error:
    st.error(f"CSV 파일을 읽는 중 오류가 발생했습니다: {error}")
    st.stop()

emergency_data.columns = emergency_data.columns.astype(str).str.strip()
required_columns = ["연도", "시도", "권역응급의료센터", "지역응급의료센터"]
missing_columns = [c for c in required_columns if c not in emergency_data.columns]

if missing_columns:
    st.error("필요한 열을 찾을 수 없습니다: " + ", ".join(missing_columns))
    st.write("현재 CSV 열 이름:", list(emergency_data.columns))
    st.stop()

emergency_data["연도"] = pd.to_numeric(emergency_data["연도"], errors="coerce")
for column in ["권역응급의료센터", "지역응급의료센터"]:
    emergency_data[column] = pd.to_numeric(
        emergency_data[column], errors="coerce"
    ).fillna(0)

emergency_data["시도_표준"] = emergency_data["시도"].apply(normalize_region_name)

available_years = sorted(emergency_data["연도"].dropna().astype(int).unique())
if not available_years:
    st.error("CSV에서 분석 가능한 연도를 찾지 못했습니다.")
    st.stop()

selected_year = st.selectbox(
    "확인할 연도를 선택하세요",
    options=available_years,
    index=len(available_years) - 1,
)

year_data = emergency_data[emergency_data["연도"].eq(selected_year)].copy()
year_data = year_data[~year_data["시도_표준"].isin(["전국", "계", "합계"])]
year_data = year_data.merge(REGION_COORDINATES, on="시도_표준", how="left")

missing_coordinates = year_data[
    year_data["latitude"].isna() | year_data["longitude"].isna()
]["시도_표준"].dropna().unique()
if len(missing_coordinates) > 0:
    st.warning("좌표와 연결되지 않은 지역: " + ", ".join(map(str, missing_coordinates)))

year_data = year_data.dropna(subset=["latitude", "longitude"]).copy()

center_type = st.radio(
    "지도에 표시할 응급의료센터 종류",
    options=["권역응급의료센터", "지역응급의료센터", "두 종류 합계"],
    horizontal=True,
)

if center_type == "두 종류 합계":
    year_data["센터수"] = (
        year_data["권역응급의료센터"] + year_data["지역응급의료센터"]
    )
    map_title = f"{selected_year}년 시도별 권역·지역응급의료센터 분포"
else:
    year_data["센터수"] = year_data[center_type]
    map_title = f"{selected_year}년 시도별 {center_type} 분포"

year_data["marker_size"] = year_data["센터수"].clip(lower=0) + 0.3

total_regional = int(year_data["권역응급의료센터"].sum())
total_local = int(year_data["지역응급의료센터"].sum())

c1, c2, c3 = st.columns(3)
c1.metric("권역응급의료센터", f"{total_regional}개")
c2.metric("지역응급의료센터", f"{total_local}개")
c3.metric("두 종류 합계", f"{total_regional + total_local}개")

st.subheader("전국 시·도별 응급의료센터 분포")

map_figure = px.scatter_map(
    year_data,
    lat="latitude",
    lon="longitude",
    size="marker_size",
    color="센터수",
    size_max=45,
    hover_name="시도_표준",
    hover_data={
        "센터수": ":.0f",
        "권역응급의료센터": ":.0f",
        "지역응급의료센터": ":.0f",
        "marker_size": False,
        "latitude": False,
        "longitude": False,
    },
    labels={
        "시도_표준": "시도",
        "센터수": "선택한 센터 수",
        "권역응급의료센터": "권역응급의료센터",
        "지역응급의료센터": "지역응급의료센터",
    },
    zoom=5.4,
    center={"lat": 36.2, "lon": 127.8},
    height=650,
)
map_figure.update_layout(
    map_style="open-street-map",
    title=map_title,
    margin={"l": 0, "r": 0, "t": 50, "b": 0},
)

st.plotly_chart(
    map_figure,
    use_container_width=True,
    key=f"emergency_center_map_{selected_year}_{center_type}",
)

st.subheader("지역별 응급의료센터 수")
display_table = year_data[
    ["시도_표준", "권역응급의료센터", "지역응급의료센터"]
].rename(columns={"시도_표준": "시도"})
display_table = display_table.sort_values(
    ["권역응급의료센터", "지역응급의료센터"], ascending=False
)
st.dataframe(display_table, use_container_width=True, hide_index=True)

st.divider()
st.error(
    "뇌졸중 의심 증상이 있으면 지도에서 병원을 직접 선택하기보다 "
    "즉시 119에 연락하는 것이 우선입니다."
)
st.link_button(
    "🚑 E-Gen에서 현재 주변 응급실 찾기",
    "https://www.e-gen.or.kr/egen/search_emergency_room.do",
    use_container_width=True,
)
with st.expander("응급의료센터 종류 설명"):
    st.markdown(
        """
- **권역응급의료센터:** 중증 응급환자 진료, 재난의료 지원 및 권역 내 교육·훈련 등을 담당합니다.
- **지역응급의료센터:** 지역 주민에게 적절한 중증 응급환자 진료를 제공하기 위해 지정된 기관입니다.
- 이 지도는 시·도별 센터 수를 나타내며, 각 기관의 실시간 병상이나 뇌졸중 치료 가능 여부를 보여주지 않습니다.
        """
    )
st.caption(
    "자료 출처: 보건복지부·공공데이터포털 시도별 응급의료기관 수 공개자료"
)
