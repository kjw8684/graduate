"""
Claude API 클라이언트 (OpenAI GPT로 대체)
OpenAI GPT를 Claude 역할로 사용한 AI 분석
"""

import os
import logging
from openai import OpenAI

logger = logging.getLogger(__name__)

# OpenAI API 키로 Claude 역할 대체
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    logger.warning("OPENAI_API_KEY가 설정되지 않았습니다. Claude 기능을 사용할 수 없습니다.")
    CLAUDE_CLIENT = None
else:
    try:
        CLAUDE_CLIENT = OpenAI(api_key=OPENAI_API_KEY)
        logger.info("Claude(OpenAI GPT) API 클라이언트 초기화 완료")
    except Exception as e:
        logger.error(f"Claude(OpenAI GPT) API 클라이언트 초기화 실패: {e}")
        CLAUDE_CLIENT = None

def expand_keywords_with_claude(keywords):
    """Claude(OpenAI GPT)를 사용한 키워드 확장"""
    if not CLAUDE_CLIENT:
        logger.warning("Claude 클라이언트가 없어 폴백 키워드 확장 사용")
        return []

    try:
        prompt = f"""
다음 키워드들과 관련된 추가 검색어들을 생성해주세요:
키워드: {', '.join(keywords)}

관련된 동의어, 유사어, 연관 개념들을 최대 10개까지 한국어로 제시해주세요.
결과는 쉼표로 구분된 키워드 목록만 제공해주세요.

예시: 인공지능, 머신러닝, 딥러닝, 자동화
"""

        response = CLAUDE_CLIENT.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "당신은 키워드 확장 전문가입니다. 주어진 키워드와 관련된 검색어들을 생성해주세요."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=200,
            temperature=0.7
        )

        result = response.choices[0].message.content.strip()
        expanded_keywords = [kw.strip() for kw in result.split(',') if kw.strip()]

        logger.info(f"Claude(GPT) 키워드 확장: {keywords} -> {expanded_keywords}")
        return expanded_keywords

    except Exception as e:
        logger.error(f"Claude(GPT) 키워드 확장 실패: {e}")
        return []

def infer_category_with_claude(query, keywords):
    """Claude(OpenAI GPT)를 사용한 카테고리 추론"""
    if not CLAUDE_CLIENT:
        logger.warning("Claude 클라이언트가 없어 폴백 카테고리 추론 사용")
        return None

    try:
        prompt = f"""
다음 검색 쿼리와 키워드를 분석하여 가장 적절한 뉴스 카테고리를 추론해주세요:

쿼리: {query}
키워드: {', '.join(keywords)}

가능한 카테고리:
- technology (기술, IT, AI, 과학)
- business (경제, 기업, 투자, 시장)
- politics (정치, 정부, 정책, 선거)
- sports (스포츠, 경기, 선수)
- entertainment (연예, 문화, 영화, 음악)
- society (사회, 교육, 의료, 환경)
- general (일반)

응답은 카테고리 이름만 제공해주세요.
"""

        response = CLAUDE_CLIENT.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "당신은 뉴스 카테고리 분류 전문가입니다. 주어진 검색 쿼리를 적절한 카테고리로 분류해주세요."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=50,
            temperature=0.3
        )

        category = response.choices[0].message.content.strip().lower()

        valid_categories = ['technology', 'business', 'politics', 'sports', 'entertainment', 'society', 'general']
        if category not in valid_categories:
            category = 'general'

        logger.info(f"Claude(GPT) 카테고리 추론: {query} -> {category}")
        return category

    except Exception as e:
        logger.error(f"Claude(GPT) 카테고리 추론 실패: {e}")
        return None

def extract_time_condition_with_claude(query):
    """Claude(OpenAI GPT)를 사용한 시간 조건 추출"""
    if not CLAUDE_CLIENT:
        logger.warning("Claude 클라이언트가 없어 폴백 시간 추출 사용")
        return None

    try:
        prompt = f"""
다음 검색 쿼리에서 시간 관련 조건을 추출해주세요:

쿼리: {query}

가능한 시간 조건:
- today (오늘, 금일)
- yesterday (어제)
- this_week (이번주)
- last_week (지난주)
- recent (최근, 최신)
- this_month (이번달)
- last_month (지난달)

시간 조건이 있으면 해당 키워드만 응답하고, 없으면 "none"이라고 응답해주세요.
"""

        response = CLAUDE_CLIENT.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "당신은 시간 조건 추출 전문가입니다. 검색 쿼리에서 시간 관련 조건을 찾아주세요."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=50,
            temperature=0.1
        )

        time_condition = response.choices[0].message.content.strip().lower()

        valid_times = ['today', 'yesterday', 'this_week', 'last_week', 'recent', 'this_month', 'last_month']
        if time_condition not in valid_times:
            time_condition = None

        logger.info(f"Claude(GPT) 시간 조건 추출: {query} -> {time_condition}")
        return time_condition

    except Exception as e:
        logger.error(f"Claude(GPT) 시간 조건 추출 실패: {e}")
        return None

def analyze_intent_with_claude(query):
    """Claude(OpenAI GPT)를 사용한 검색 의도 분석"""
    if not CLAUDE_CLIENT:
        logger.warning("Claude 클라이언트가 없어 폴백 의도 분석 사용")
        return {"intent": "general", "confidence": 0.5}

    try:
        prompt = f"""
다음 검색 쿼리의 사용자 의도를 분석해주세요:

쿼리: {query}

가능한 의도:
- recent: 최신/최근 정보를 원함
- detailed: 상세한/자세한 분석을 원함
- summary: 요약/간단한 정보를 원함
- general: 일반적인 정보 검색

응답 형식:
의도: [intent]
신뢰도: [0.0-1.0 사이의 수치]

예시:
의도: recent
신뢰도: 0.8
"""

        response = CLAUDE_CLIENT.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "당신은 검색 의도 분석 전문가입니다. 사용자의 검색 쿼리에서 의도와 신뢰도를 분석해주세요."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=100,
            temperature=0.3
        )

        result = response.choices[0].message.content.strip()
        lines = result.split('\n')

        intent = "general"
        confidence = 0.5

        for line in lines:
            if line.startswith("의도:"):
                intent = line.split(":")[1].strip()
            elif line.startswith("신뢰도:"):
                try:
                    confidence = float(line.split(":")[1].strip())
                except:
                    confidence = 0.5

        valid_intents = ['recent', 'detailed', 'summary', 'general']
        if intent not in valid_intents:
            intent = 'general'

        result_dict = {
            "intent": intent,
            "confidence": min(max(confidence, 0.0), 1.0)
        }

        logger.info(f"Claude(GPT) 의도 분석: {query} -> {result_dict}")
        return result_dict

    except Exception as e:
        logger.error(f"Claude(GPT) 의도 분석 실패: {e}")
        return {"intent": "general", "confidence": 0.5}
