import streamlit as st
from datetime import datetime


st.set_page_config(
    page_title="뇌졸중 경고 증상 확인",
    page_icon="🧠",
    layout="wide",
)


# =========================================================
# 페이지 제목
# =========================================================

st.title("🧠 뇌졸중 경고 증상 BE-FAST 확인")

st.error(
    "⚠️ 지금 갑작스러운 마비, 언어장애, 시야장애, "
    "심한 균형장애 또는 의식 변화가 있다면 "
    "설문을 끝까지 기다리지 말고 즉시 119에 전화하십시오."
)

st.caption(
    "이 기능은 교육용 경고 증상 확인 도구입니다. "
    "의사의 진찰이나 뇌 CT·MRI를 대신하지 않으며, "
    "뇌졸중을 진단하거나 배제할 수 없습니다."
)


# =========================================================
# BE-FAST 설명
# =========================================================

with st.expander("BE-FAST란 무엇인가요?", expanded=True):
    st.markdown(
        """
### 뇌졸중의 대표적인 경고 증상

- **B — Balance:** 갑자기 중심을 잡기 어렵거나 심하게 어지럽습니다.
- **E — Eyes:** 갑자기 한쪽 또는 양쪽 눈이 잘 보이지 않거나 겹쳐 보입니다.
- **F — Face:** 한쪽 입꼬리가 처지거나 얼굴이 비대칭입니다.
- **A — Arms:** 한쪽 팔이나 다리에 힘이 빠지거나 감각이 둔해집니다.
- **S — Speech:** 말이 어눌하거나 말을 이해·표현하기 어렵습니다.
- **T — Time:** 한 가지라도 갑자기 나타나면 즉시 119에 연락합니다.

**점수의 합계보다 증상이 갑자기 나타났는지가 더 중요합니다.**
        """
    )


# =========================================================
# 증상 확인 설문
# =========================================================

st.subheader("1. 지금 갑자기 나타난 증상을 확인하세요")

st.info(
    "각 문항에서 현재 갑자기 나타난 증상이 있으면 ‘예’를 선택하십시오. "
    "판단하기 어려운 경우에도 안전을 위해 ‘잘 모르겠음’을 선택하십시오."
)

answer_options = [
    "아니요",
    "예",
    "잘 모르겠음",
]

balance_answer = st.radio(
    "B. 갑자기 중심을 잡기 어렵거나 심하게 어지럽습니까?",
    options=answer_options,
    horizontal=True,
    key="balance_answer",
)

eyes_answer = st.radio(
    "E. 갑자기 한쪽 또는 양쪽 눈이 잘 보이지 않거나 겹쳐 보입니까?",
    options=answer_options,
    horizontal=True,
    key="eyes_answer",
)

face_answer = st.radio(
    "F. 웃어 보았을 때 한쪽 입꼬리가 처지거나 얼굴이 비대칭입니까?",
    options=answer_options,
    horizontal=True,
    key="face_answer",
)

arms_answer = st.radio(
    "A. 두 팔을 들어 보았을 때 한쪽 팔이 내려가거나 힘이 빠집니까?",
    options=answer_options,
    horizontal=True,
    key="arms_answer",
)

speech_answer = st.radio(
    "S. 갑자기 말이 어눌하거나 말을 이해하거나 표현하기 어렵습니까?",
    options=answer_options,
    horizontal=True,
    key="speech_answer",
)

other_answer = st.radio(
    "기타. 갑작스러운 매우 심한 두통, 의식 저하 또는 심한 혼란이 있습니까?",
    options=answer_options,
    horizontal=True,
    key="other_answer",
)


# =========================================================
# 증상 시작 시각
# =========================================================

st.subheader("2. 증상 시작 시각을 확인하세요")

onset_known = st.radio(
    "증상이 시작된 시각 또는 마지막으로 정상이었던 시각을 알고 있습니까?",
    options=["예", "아니요"],
    horizontal=True,
    key="onset_known",
)

if onset_known == "예":
    onset_col1, onset_col2 = st.columns(2)

    with onset_col1:
        onset_date = st.date_input(
            "증상 발생 날짜 또는 마지막 정상 날짜",
            key="onset_date",
        )

    with onset_col2:
        onset_time = st.time_input(
            "증상 발생 시각 또는 마지막 정상 시각",
            key="onset_time",
        )

    onset_datetime = datetime.combine(
        onset_date,
        onset_time,
    )

    st.write(
        "기록된 시각:",
        onset_datetime.strftime("%Y-%m-%d %H:%M"),
    )

else:
    st.warning(
        "시각을 정확히 몰라도 119 신고를 미루지 마십시오. "
        "마지막으로 정상 모습을 확인한 시각을 기억나는 범위에서 "
        "119 구급대에 알려주십시오."
    )


# =========================================================
# 결과 판정
# =========================================================

st.subheader("3. 확인 결과")

symptom_answers = {
    "균형장애 또는 심한 어지럼": balance_answer,
    "시야장애 또는 복시": eyes_answer,
    "얼굴 비대칭": face_answer,
    "한쪽 팔다리 위약": arms_answer,
    "언어장애": speech_answer,
    "심한 두통 또는 의식 변화": other_answer,
}

warning_symptoms = [
    symptom_name
    for symptom_name, answer in symptom_answers.items()
    if answer in ["예", "잘 모르겠음"]
]

warning_count = len(warning_symptoms)


if warning_count >= 1:
    st.error(
        "🚨 뇌졸중 의심 경고 증상이 한 가지 이상 확인되었습니다."
    )

    st.markdown(
        f"""
### 지금 즉시 119에 전화하십시오

확인된 경고 항목 수: **{warning_count}개**

확인된 증상:

**{", ".join(warning_symptoms)}**

#### 지금 해야 할 행동

1. 즉시 **119에 전화**하십시오.
2. 환자가 직접 운전하지 마십시오.
3. 증상이 좋아지는지 기다리지 마십시오.
4. 음식, 물 또는 임의의 약을 먹이지 마십시오.
5. 증상 시작 시각 또는 마지막 정상 시각을 구급대에 알려주십시오.
6. 증상이 잠깐 사라졌더라도 응급평가를 받으십시오.
        """
    )

    st.markdown(
        """
<a href="tel:119"
   style="
       display:inline-block;
       padding:16px 28px;
       background-color:#d62728;
       color:white;
       text-decoration:none;
       border-radius:10px;
       font-size:22px;
       font-weight:bold;">
📞 119 전화하기
</a>
        """,
        unsafe_allow_html=True,
    )

    st.caption(
        "전화 버튼은 스마트폰에서 작동합니다. "
        "컴퓨터에서는 휴대전화로 119를 직접 누르십시오."
    )

    st.link_button(
        "🏥 중앙응급의료센터 E-Gen 응급실 찾기",
        "https://www.e-gen.or.kr/egen/search_emergency_room.do",
        use_container_width=True,
    )

else:
    st.warning(
        "현재 선택한 대표 경고 증상은 없습니다. "
        "그러나 이 결과만으로 뇌졸중을 배제할 수 없습니다."
    )

    st.markdown(
        """
다음 상황에서는 설문 결과와 관계없이 즉시 119에 연락하십시오.

- 갑작스러운 한쪽 마비 또는 감각 이상
- 갑작스러운 언어장애
- 갑작스러운 시야장애
- 갑작스러운 의식 변화
- 평소와 다른 심각한 신경학적 증상
        """
    )


# =========================================================
# 중요한 안내
# =========================================================

st.divider()

st.markdown(
    """
### 중요한 안내

- 이 페이지는 의료진의 진단을 대신하지 않습니다.
- 한 가지 증상만 있어도 뇌졸중일 수 있습니다.
- 증상이 잠시 좋아져도 일과성 허혈발작일 수 있습니다.
- 이 앱은 이름, 전화번호, 주소 또는 설문 결과를 저장하지 않습니다.
- 응급상황에서는 앱 사용보다 119 신고가 우선입니다.
    """
)
