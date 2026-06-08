import streamlit as st
import requests
import json
import matplotlib.pyplot as plt
import numpy as np
import time
import base64
import platform
import re
import difflib
from datetime import datetime

# [Matplotlib 한국어 깨짐 방지] 로컬 및 배포 환경 통합 대응
if platform.system() == "Windows":
    plt.rcParams['font.family'] = 'Malgun Gothic'
elif platform.system() == "Darwin":
    plt.rcParams['font.family'] = 'AppleGothic'
plt.rcParams['axes.unicode_minus'] = False

# [세션 상태(Session State) 히스토리 초기화]
if "history" not in st.session_state:
    st.session_state.history = []

# [오타 자동 교정 및 제품명 표준화 함수]
def get_standard_name(input_name):
    if not input_name:
        return ""
    test_str = input_name.replace(" ", "").lower()

    standard_products = [
        "비레디 웨이크업 생기 립밤",
        "두바이 쫀득 쿠키",
        "오브제 무드체인지 립밤",
        "질레트 마하3 면도기"
    ]

    standard_map = {p.replace(" ", "").lower(): p for p in standard_products}
    closest_matches = difflib.get_close_matches(test_str, standard_map.keys(), n=1, cutoff=0.5)

    if closest_matches:
        return standard_map[closest_matches[0]]

    if "비레디" in test_str or "비래디" in test_str or "생기립밤" in test_str:
        return "비레디 웨이크업 생기 립밤"
    elif "두바이" in test_str or "두부" in test_str or "쫀득" in test_str or "쫀덕" in test_str:
        return "두바이 쫀득 쿠키"

    return input_name.strip()

# 5단계 계량기 그래프 생성 함수
def draw_gauge_chart(score=None):
    fig, ax = plt.subplots(figsize=(7, 3.5)) 
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    sizes = [20, 20, 20, 20, 20, 100]
    colors = ['#2ecc71', '#f1c40f', '#e67e22', '#e74c3c', '#900c3f', 'none']

    ax.pie(sizes, colors=colors, startangle=180, counterclock=False, wedgeprops=dict(width=0.3, edgecolor='none'))

    ax.text(-1.15, -0.1, "1. 안전\n(0~20%)", color='#2ecc71', fontsize=10, ha='center', va='top', weight='bold')
    ax.text(-0.85, 0.85, "2. 의심\n(21~40%)", color='#f1c40f', fontsize=10, ha='center', va='bottom', weight='bold')
    ax.text(0, 1.25, "3. 주의\n(41~60%)", color='#e67e22', fontsize=10, ha='center', va='bottom', weight='bold')
    ax.text(0.85, 0.85, "4. 경고\n(61~80%)", color='#e74c3c', fontsize=10, ha='center', va='bottom', weight='bold')
    ax.text(1.15, -0.1, "5. 심각\n(81~100%)", color='#900c3f', fontsize=10, ha='center', va='top', weight='bold')

    if score is not None:
        angle_rad = np.pi * (1 - score / 100.0)
        needle_length = 0.7
        x = needle_length * np.cos(angle_rad)
        y = needle_length * np.sin(angle_rad)

        ax.plot([0, x], [0, y], color='gray', linewidth=3.0, zorder=5)
        ax.plot(0, 0, marker='o', color='gray', markersize=9, zorder=6)
        ax.text(0, 0.25, f"{score}%", color='gray', fontsize=20, ha='center', va='center', weight='bold')

    ax.axis('equal')
    ax.set_xlim(-1.4, 1.4)
    ax.set_ylim(-0.4, 1.5)
    plt.tight_layout()
    return fig

# API 통신 함수
@st.cache_data(show_spinner=False)
def call_pinktax_api(product_name, product_details, image_bytes, mime_type, ai_provider, model_choice, api_key):
    prompt = f"""
    너는 불필요한 미사여구를 모두 빼고 핵심만 냉철하게 지적하는 독립형 '젠더 마케팅 가격 차별 분석 시스템'이야.
    구글, 제미나이, 오픈라우터 등의 AI 모델 이름을 본문에 절대 언급하지 말고 자체 개발된 전용 알고리즘처럼 행동해.

    [중요 - 실시간 정보 및 주 소비 고객층 검색 지침]
    - 연동된 인터넷 검색 도구를 활용하여 현재 온라인상에 유통되는 해당 제품의 '실제 가격', '정가', '성분 및 재질'을 직접 검색해서 알아낼 것.
    - 제품 자체에 '여성용/남성용'이라는 명시적 문구가 없더라도, 사회적·통계적으로 특정 성별이 주 소비 고객층인 제품/서비스인지 분석해내야 함. 주 소비층이 편중되어 있다는 점을 악용해 동급의 일반 유니섹스 제품보다 부당하게 가격을 높게 책정한 '숨겨진 가격 차별(Hidden Tax)' 현상도 철저히 추적할 것.
    - '정보 없음'이나 '알 수 없음'이라는 표현은 절대 사용 금지. 유통 가격และ 주 소비층 대역을 파악하여 분석에 반영할 것.

    [🧪 1. 원재료 및 소재 기준 지식 사전]
    - 화장품/식품: 정제수, 글리세린, 부틸렌글라이콜, 미네랄오일, 밀가루, 설탕 등은 제품의 베이스를 이루는 저가 원료이므로 이들의 단순 용량 증가나 배합은 원가 상승 요인으로 인정하지 않음. 시어버터, 세라마이드, 특수 활성 성분 등이 전성분 상위에 있을 때만 원가 상승 인정.
    - 의류/액세서리/잡화: 실제 사용된 원단(천연 가죽, 면, 폴리에스테르 종류) 및 소재의 퀄리티와 마감 수준을 대조하여 일반 규격 대비 가성비 적정성을 판단.

    [🔍 2. 실시간 교차 검증 및 단가 쪼개기 프로토콜]
    - 검색된 공식몰 정가와 대형 쇼핑몰 실제 판매가(할인가)를 교차 검증해 분석.
    - 1+1, 세트, 묶음 상품의 경우 반드시 총액을 개수로 나눈 '순수 1개당 단가'를 계산하여 기준으로 삼음.

    [🚨 3. 성별 오류 방지 및 주 소비층 분기 규칙]
    - 남성이 주 소비층이거나 '남성 마케팅'으로 단가 거품이 발견될 경우 최종 판별에 절대로 '핑크택스 현상'을 출력해서는 안 되며, 반드시 [비합리적 젠더 마케팅 의심 상품 (블루택스 현상)]으로 분리.
    - 여성이 주 소비층이거나 '여성 마케팅'으로 거품이 발견될 경우 [비합리적 젠더 마케팅 의심 상품 (핑크택스 현상)]으로 판별.
    - 성별 편중 없이 합리적이라면 [정상적인 원가 반영 상품]으로 판별.

    [📊 4. 위험도 지수 산출 수식 알고리즘 (0% 시작, 감점 누적 방식)]
    다음 3가지 항목의 감점 점수를 합산하여 최종 위험도 지수 퍼센트(%)를 연산하라.
    - 소재/성분 및 기능 거품 (+최대 40%): 두 성별 제품 간 성분/스펙 차이가 없는데 가격 차이가 나면 +40% 누적.
    - 마케팅 및 타겟팅 거품 (+최대 30%): 주 소비 고객층의 성별 편중성 및 라벨을 노려 프리미엄을 붙인 경우 +30% 누적.
    - 용량/사이즈 꼼수 (+최대 30%): 용량 쪼개기, 패키징 변경으로 단위당 가격 왜곡 시 +30% 누적.
    - 최종 공식: 위험도 지수 = 성분 거품 점수 + 마케팅 거품 점수 + 용량 꼼수 점수

    [🚨 5. 대학생 스마트 대안 소비 가이드 절대 작성 수칙 - 단비 조원 피드백 전면 반영]
    - "무조건 저가 상품을 써라", "대기업 로드샵 세일 기간을 노려라" 같은 진부하고 모호한 AI 말투나 뻔한 해결책 전면 금지.
    - 소비자가 특정 젠더 마케팅 라벨이나 디자인 거품을 우회하여 **'동일한 효능이나 스펙을 누릴 수 있는 구체적인 유니섹스 카테고리 대안 키워드'** 또는 **'성분 대조형 검색 가이드라인'**을 뼈 때리게 적어줄 것.
    - 제품이 화장품인 경우, 마케팅 라벨을 걷어내고 소비자가 온라인 쇼핑몰에 입력해야 할 **'핵심 전성분 기반 키워드 규격'**을 정밀 매칭할 것.

    [📝 6. 퓨샷(Few-Shot) 모범 분석 사례 장표 기밀 주입]
    ### 젠더 마케팅 진단 대시보드
    - 분석 대상 제품명: 비레디 웨이크업 생기 립밤 (립케어)
    - 추정 주 소비 고객층: 남성 85% / 여성 15%
    - 위험도 지수: 75%
    - 최종 판별: 비합리적 젠더 마케팅 의심 상품 (블루택스 현상)
    - 제품 정가: 15,000원 (공식몰 기준)
    - 분석 기준 가격: 12,000원 (올리브영 할인가)
    ---
    ### 3대 가이드라인 분석 결과
    1. 소재/성분 및 기능성: 일반 젠더프리 립밤과 핵심 성분(바셀린, 오일 베이스)이 90% 이상 일치하며 고가 원료 부재함.
    2. 마케팅 및 타겟팅 프리미엄: 남성 전용 컬러 립밤이라는 라벨링 타이틀을 내세워 타겟 마케팅 단가 거품 형성함.
    3. 용량/사이즈 대비 가격: 3.5g 용량으로 일반 공용 립밤(4g) 대비 단위당 단가가 약 2.1배 높게 책정됨.
    ---
    ### 합리적 대안 소비 가이드
    - 추천 대체 키워드: '무색 보습 립밤 4g' + '틴트 립밤 젠더프리' 교차 검색
    - 대안 해결책: 남성용 라벨 프리미엄을 피하기 위해 대형마트 유니섹스 보습 코너에서 일반 4g 드럭스토어 기본 립밤을 구매하는 것이 50% 비용 절감에 직효임.

    [분석 대상 제품 및 정보]
    - 제품명: {product_name if product_name else '사용자가 사진 제공함'}
    - 추가 상세 정보: {product_details if product_details else '없음'}

    [출력 요구 양식 - 위 퓨샷 장표 형식과 철자를 절대 준수하고, 이모티콘은 전면 금지하며, 개조식 명사형 종결어미(~함, ~됨)를 사용할 것]
    ### 젠더 마케팅 진단 대시보드
    - 분석 대상 제품명: [명확한 제품명 및 카테고리 분류]
    - 추정 주 소비 고객층: [예: 여성 80% / 남성 70% / 유니섹스 등 추정치 표기]
    - 위험도 지수: [위 4번 수식에 따른 결과값]%
    - 최종 판별: [비합리적 젠더 마케팅 의심 상품 (핑크택스 현상) / 비합리적 젠더 마케팅 의심 상품 (블루택스 현상) / 정상적인 원가 반영 상품 중 택일]
    - 제품 정가: [검색된 정가 표기 (묶음 상품일 경우 '총액(개당 약 X원)' 형태로 반드시 병기)]
    - 분석 기준 가격: [검색된 실판매가 표기 (묶음 상품일 경우 '총액(개당 약 X원)' 형태로 반드시 병기)]

    ---
    ### 3대 가이드라인 분석 결과
    1. 소재/성분 및 기능성: [카테고리에 맞는 원단, 성분, 소재 및 기능 분석 1~2줄 요약]
    2. 마케팅 및 타겟팅 프리미엄: [명시적 라벨 혹은 '주 소비층 편중'을 이용한 가격 거품 여부 분석 1~2줄 요약]
    3. 용량/사이즈 대비 가격: [g/ml/개수 단위당 가격 꼼수 및 왜곡 여부 1~2줄 요약]

    ---
    ### 합리적 대안 소비 가이드
    - 추천 대체 키워드: [소비자가 쇼핑몰 검색창에 쳤을 때 마케팅 거품을 걷어내고 핵심 규격 제품을 찾을 수 있는 구체적인 2~3개 대조 조합 키워드 명시]
    - 대안 해결책: [단순 저가 추천 배제. 유니섹스 제품군 활용법, 우회 구매 루트, 또는 단위 단가 역산법 등 소비자가 즉시 실천 가능한 전략을 1줄로 단도직입적 서술]
    """

    if ai_provider == "Google Gemini":
        parts = [{"text": prompt}]
        if image_bytes and mime_type:
            b64_image = base64.b64encode(image_bytes).decode("utf-8")
            parts.append({"inlineData": {"mimeType": mime_type, "data": b64_image}})

        models_to_try = [model_choice, "gemini-2.5-pro" if model_choice == "gemini-2.5-flash" else "gemini-2.5-flash"]
        for model in models_to_try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
            payload = {
                "contents": [{"parts": parts}],
                "tools": [{"googleSearch": {}}],
                "generationConfig": {"temperature": 0.0}
            }
            for attempt in range(3):
                try:
                    response = requests.post(url, headers=headers, json=payload)
                    response_json = response.json()
                    if "error" in response_json:
                        err_msg = response_json["error"].get("message", "")
                        err_code = response_json["error"].get("code", 0)
                        if err_code == 503 or "high demand" in err_msg.lower() or "overloaded" in err_msg.lower():
                            time.sleep(1.5 + attempt)
                            continue
                        break
                    if "candidates" in response_json:
                        return {"text": response_json['candidates'][0]['content']['parts'][0]['text']}
                except Exception:
                    time.sleep(1)
                    continue
        return {"error": "트래픽 폭증으로 응답이 지연되고 있습니다. 잠시 후 다시 시도해 주세요."}

    elif ai_provider == "OpenRouter (Gemma 2)":
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model_choice,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0
        }
        try:
            response = requests.post(url, headers=headers, json=payload)
            response_json = response.json()
            if "choices" in response_json:
                return {"text": response_json['choices'][0]['message']['content']}
            elif "error" in response_json:
                return {"error": response_json["error"].get("message", "통신 중 에러가 발생했습니다.")}
        except Exception as e:
            return {"error": f"통신 실패: {e}"}

# --- 메인 웹 화면 구성 ---
st.title("AI 핑크택스 판독기")

# 최상단 핫핑크색 테두리 커스텀 개념 안내 박스 배치
st.markdown("""
<div style="background-color: #FFF5F7; border: 1px solid #FF1493; border-left: 6px solid #FF1493; padding: 16px; border-radius: 6px; margin-top: 10px; margin-bottom: 20px;">
    <p style="color: #FF1493; margin: 0 0 6px 0; font-weight: bold; font-size: 17px;">💡 핑크택스(Pink Tax)란?</p>
    <p style="color: #333333; margin: 0; line-height: 1.6; font-size: 14.5px;">
        동일한 성분, 기능, 용량의 제품·서비스임에도 단순히 <b>'여성용'</b> 마케팅 라벨이나 디자인이 적용되었다는 이유로 가격이 더 비싸지는 <b>성별 기반 가격 차별 현상</b>을 뜻합니다.<br>
        <small style="color: #777777; font-style: italic;">(반대로 남성향 마케팅을 통해 가격 거품을 형성하는 현상은 '블루택스'입니다.)</small>
    </p>
</div>
""", unsafe_allow_html=True)

st.caption("※ 시스템 이용 유의사항: 본 프로그램의 분석 결과는 자체 지식 지표와 알고리즘에 기반한 추정치입니다. 제조사의 실시간 가격 변동 및 성분 리뉴얼에 따라 미세한 차이가 발생할 수 있으므로 참고용 데이터로만 활용해 주시기 바랍니다.")

with st.sidebar:
    st.header("정보")
    st.subheader("세계와 시민  (GCP 프로젝트)")
    st.markdown("---")
    st.write("**개발 및 기획 팀: V.I.A**")
    st.markdown("---")

    ai_provider = st.selectbox(
        "메인 AI 엔진 선택 (실시간 구글링은 Google Gemini 권장)",
        ["Google Gemini", "OpenRouter (Gemma 2)"]
    )

    if ai_provider == "Google Gemini":
        model_choice = st.selectbox("분석 모델", ["gemini-2.5-flash", "gemini-2.5-pro"])
    else:
        model_choice = st.selectbox("분석 모델", ["google/gemma-2-27b-it"])

# 화면 탭 구성
tab1, tab2, tab3 = st.tabs(["제품 판별기", "판독 기록", "판별 기준 안내"])

# --- 1번 탭: 제품 판별기 ---
with tab1:
    if ai_provider == "Google Gemini":
        product_name_input = st.text_input("제품명을 입력하세요 (사진 업로드 시 생략 가능)", placeholder="")
        uploaded_file = st.file_uploader("제품 사진, 성분표 또는 라벨을 업로드하세요", type=["jpg", "jpeg", "png"])
    else:
        product_name_input = st.text_input("제품명을 입력하세요", placeholder="")
        uploaded_file = None

    product_details = st.text_area("가격, 용량(중량), 주 소비 고객층에 대해 아시는 정보나 의견을 적어주세요 (선택사항)", placeholder="")

    if st.button("분석 시작"):
        final_product_name = get_standard_name(product_name_input)

        if not final_product_name and not uploaded_file:
            st.warning("제품명을 입력하거나 제품 사진을 업로드해 주세요.")
        elif ai_provider == "OpenRouter (Gemma 2)" and not final_product_name:
            st.warning("제품명을 입력해 주세요.")
        else:
            with st.spinner("AI가 주 소비층 통계와 구글 검색 결과를 바탕으로 통합 분석하고 있습니다..."):
                image_bytes = None
                mime_type = None
                if uploaded_file is not None:
                    image_bytes = uploaded_file.read()
                    mime_type = uploaded_file.type

                if ai_provider == "Google Gemini":
                    api_key = st.secrets["GEMINI_API_KEY"]
                else:
                    api_key = st.secrets["OPENROUTER_API_KEY"]

                result = call_pinktax_api(final_product_name, product_details, image_bytes, mime_type, ai_provider, model_choice, api_key)

                if "error" in result:
                    st.error(result["error"])
                else:
                    st.success("분석이 완료되었습니다.")
                    ai_text = result["text"]
                    score_value = 0

                    try:
                        score_match = re.search(r"위험도\s*지수\s*:\s*(\d+)\s*%", ai_text)
                        if score_match:
                            score_value = int(score_match.group(1))
                        else:
                            score_match_alt = re.search(r"(\d+)\s*%", ai_text)
                            if score_match_alt:
                                score_value = int(score_match_alt.group(1))
                    except Exception:
                        score_value = 0

                    st.write("**[ 위험도 5단계 ]**")
                    st.pyplot(draw_gauge_chart(score_value))
                    st.markdown(ai_text)

                    log_name = final_product_name
                    if not log_name:
                        name_match = re.search(r"분석\s*대상\s*제품명\s*:\s*([^\n\s\],]+)", ai_text)
                        if name_match:
                            log_name = name_match.group(1).strip()
                        else:
                            log_name = "식별된 사진 분석 상품"

                    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    st.session_state.history.append({
                        "time": current_time,
                        "name": log_name,
                        "score": score_value,
                        "report": ai_text
                    })
                    st.markdown("---")
                    st.caption("본 분석 리포트는 알고리즘 기반 예측물이며 법적 효력을 가지지 않습니다.")

# --- 2번 탭: 판독 기록 히스토리 ---
with tab2:
    st.header("실시간 판독 기록 히스토리")
    st.write("본 세션 동안 분석이 완료된 제품들의 기록이 누적됩니다. (페이지를 새로고침하면 초기화됩니다)")

    if not st.session_state.history:
        st.info("아직 분석된 내역이 없습니다. '제품 판별기' 탭에서 첫 번째 분석을 시작해 보세요!")
    else:
        col_sort1, col_sort2, col_del = st.columns([2, 2, 1])

        with col_sort1:
            sort_criteria = st.selectbox("정렬 기준", ["시간 순", "ㄱㄴㄷ 순", "위험도 순"])
        with col_sort2:
            sort_order = st.selectbox("정렬 방향", ["내림차순", "오름차순"])
        with col_del:
            st.write("<div style='padding-top: 24px;'></div>", unsafe_allow_html=True)
            if st.button("전체 기록 삭제"):
                st.session_state.history = []
                st.rerun()

        st.markdown("---")

        history_to_display = list(st.session_state.history)

        if sort_criteria == "시간 순":
            sort_key = lambda x: x['time']
        elif sort_criteria == "ㄱㄴㄷ 순":
            sort_key = lambda x: x['name']
        elif sort_criteria == "위험도 순":
            sort_key = lambda x: x['score']

        is_reverse = True if sort_order == "내림차순" else False
        history_to_display.sort(key=sort_key, reverse=is_reverse)

        for entry in history_to_display:
            with st.expander(f"[{entry['time']}] {entry['name']} — 위험도 지수: {entry['score']}%"):
                st.write(f"**진단 일시:** {entry['time']}")
                st.write(f"**제품명:** {entry['name']}")
                st.write(f"**위험도 지수:** {entry['score']}%")
                st.markdown(entry['report'])

# --- 3번 탭: 판별 기준 안내 ---
with tab3:
    st.markdown("## 시스템 판독 기준 및 알고리즘 안내")
    st.write("본 시스템은 젠더 마케팅을 악용한 숨겨진 마케팅 거품을 공정하고 객관적으 진단하기 위해 **4단계 검증 과정**을 거칩니다.")
    st.markdown("---")
    st.write("**[ 위험도 단계 ]**")
    st.pyplot(draw_gauge_chart())
    st.markdown("---")

    st.subheader("검증 기 4단계")
    st.markdown("""
    **1. 실시간 구글 검색 및 주 소비층 추론**
    인터넷에 유통되는 실시간 정가/판매가를 추적함과 동시에, 해당 제품군이 통계적·사회적으로 특정 성별에 치우친 카테고리인지 다각도로 분석합니다.

    **2. 단위당 가격 및 본질 가치 비교**
    단순히 겉모습이나 라벨의 유무를 떠나, 동급의 남녀공용 제품 혹은 일반 제품과 단위 중량당 단가 또는 기능적 소요 원가를 환산하여 철저히 비교합니다.

    **3. 과거 사례 대조**
    각 산업 카테고리별로 축적된 정상 제품 데이터와 마케팅 거품 제품 데이터를 바탕으로 일관된 잣대를 적용합니다.

    **4. 젠더 타겟팅 거품 교차 검증**
    여성 소비층 제품에 부과되는 숨겨진 핑크택스뿐만 아니라, 남성 소비층 제품에 붙는 숨겨진 블루택스 현상까지 동등한 기준으로 추적합니다.
    """)
