"""
진짜 MCP (Model Context Protocol) 클라이언트
Claude Desktop을 통해 MCP 서버와 통신
"""

import asyncio
import json
import logging
import subprocess
import tempfile
import os
import sys
from typing import Dict, List, Any, Optional

# 현재 디렉토리를 sys.path에 추가
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from claude_client import (
    expand_keywords_with_claude,
    infer_category_with_claude,
    extract_time_condition_with_claude,
    analyze_intent_with_claude
)

# 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RealMCPClient:
    """진짜 MCP 클라이언트 - MCP 서버와 직접 통신"""

    def __init__(self):
        self.mcp_server_path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "mcp_server",
            "real_mcp_server.py"
        )
        self.process = None
        self.request_id = 0
        self._connected = False

    def is_connected(self) -> bool:
        """MCP 서버 연결 상태 확인"""
        return self._connected

    def _fallback_analyze_intent(self, query: str) -> dict:
        """폴백 의도 분석"""
        query_lower = query.lower()
        
        # 의도별 키워드 매핑
        intent_patterns = {
            'recent': ['최근', '최신', '새로운', '오늘', '어제', '지금'],
            'detailed': ['자세한', '상세한', '분석', '심층', '구체적인', '왜', '어떻게'],
            'summary': ['요약', '간단한', '개요', '핵심', '정리'],
            'general': ['뉴스', '소식', '기사', '정보']
        }
        
        intent_scores = {}
        for intent, patterns in intent_patterns.items():
            score = sum(1 for pattern in patterns if pattern in query_lower)
            if score > 0:
                intent_scores[intent] = score
        
        if intent_scores:
            best_intent = max(intent_scores.items(), key=lambda x: x[1])
            intent = best_intent[0]
            confidence = min(best_intent[1] / 2.0, 1.0)
        else:
            intent = "general"
            confidence = 0.5
        
        return {
            "intent": intent,
            "confidence": confidence
        }

    def _run_tool_sync(self, tool_name: str, arguments: dict) -> dict:
        """동기적으로 MCP 서버 도구 실행"""
        try:
            # MCP 서버에 직접 요청
            cmd = [
                'python3', self.mcp_server_path,
                '--tool', tool_name,
                '--args', json.dumps(arguments)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0 and result.stdout:
                try:
                    response = json.loads(result.stdout)
                    self._connected = True
                    return response
                except json.JSONDecodeError:
                    logger.warning(f"MCP 서버 응답 JSON 파싱 실패: {result.stdout}")
            else:
                logger.warning(f"MCP 서버 호출 실패: {result.stderr}")
                
        except Exception as e:
            logger.error(f"MCP 서버 호출 중 오류: {e}")
            
        self._connected = False
        return None

    def get_next_request_id(self) -> int:
        self.request_id += 1
        return self.request_id

    def extract_keywords_from_query(self, query: str) -> List[str]:
        """자연어 쿼리에서 핵심 키워드 추출"""
        import re

        # 불용어 목록 (검색에 도움이 안 되는 단어들)
        stop_words = [
            "관련된", "관련", "에", "대한", "대해", "에서", "으로", "로", "이", "가", "을", "를",
            "은", "는", "의", "와", "과", "하고", "그리고", "기사", "뉴스", "정보", "내용",
            "보여줘", "보여주세요", "알려줘", "알려주세요", "찾아줘", "찾아주세요", "검색",
            "어떤", "어떻게", "무엇", "언제", "어디", "왜", "누구", "최근", "오늘", "요즘"
        ]

        # 한글 단어 추출 (2글자 이상)
        korean_words = re.findall(r'[가-힣]{2,}', query)

        # 영어 단어 추출 (2글자 이상)
        english_words = re.findall(r'[a-zA-Z]{2,}', query)

        # 숫자 포함 단어 (년도, 날짜 등)
        number_words = re.findall(r'[0-9]{2,}', query)

        # 모든 키워드 합치기
        all_words = korean_words + english_words + number_words

        # 불용어 제거
        keywords = [word for word in all_words if word not in stop_words]

        # 중복 제거 및 길이순 정렬 (긴 단어가 더 구체적)
        keywords = list(set(keywords))
        keywords.sort(key=len, reverse=True)

        # 최대 5개까지만 사용
        return keywords[:5]

    async def analyze_search_intent_async(self, query: str) -> Dict[str, Any]:
        """자연어 쿼리의 의도 및 맥락 분석 (비동기 - Claude 활용)"""

        # 핵심 키워드 추출
        keywords = self.extract_keywords_from_query(query)

        # Claude를 통한 관련 용어 확장
        related_terms = await self.expand_keywords_with_claude(keywords)

        # 카테고리 추론
        category = self.infer_category(query, keywords)

        # 시간 조건 분석
        time_filter = self.extract_time_condition(query)

        # 검색 의도 분석
        intent = self.analyze_intent("사용자의 검색 의도를 분석해주세요", query)

        return {
            "original_query": query,
            "keywords": keywords,
            "related_terms": related_terms,
            "category": category,
            "time_filter": time_filter,
            "intent": intent
        }

    def analyze_search_intent(self, query: str) -> Dict[str, Any]:
        """자연어 쿼리의 의도 및 맥락 분석 (동기 - fallback 사용)"""

        # 핵심 키워드 추출
        keywords = self.extract_keywords_from_query(query)

        # 관련 용어 확장 (fallback 방식)
        related_terms = self.expand_keywords(keywords)

        # 카테고리 추론
        category = self.infer_category(query, keywords)

        # 시간 조건 분석
        time_filter = self.extract_time_condition(query)

        # 검색 의도 분석
        intent = self.analyze_intent("사용자의 검색 의도를 분석해주세요", query)

        return {
            "original_query": query,
            "keywords": keywords,
            "related_terms": related_terms,
            "category": category,
            "time_filter": time_filter,
            "intent": intent
        }

    async def expand_keywords_with_claude_async(self, keywords: List[str]) -> List[str]:
        """Claude를 사용하여 키워드 확장 (비동기)"""
        try:
            # MCP를 통해 Claude에게 키워드 확장 요청
            prompt = f"""
다음 검색 키워드들과 관련된 용어들을 확장해주세요.
원본 키워드: {', '.join(keywords)}

확장 조건:
1. 동의어, 유사어, 관련어 포함
2. 한국어 뉴스 검색에 유용한 용어들
3. 너무 포괄적이지 않은 구체적인 용어들
4. 최대 10개까지

다음 형식으로 응답해주세요:
["확장어1", "확장어2", "확장어3", ...]
"""

            result = await self.call_tool("expand_keywords", {
                "prompt": prompt,
                "keywords": keywords
            })

            if result and "expanded_terms" in result:
                expanded = result["expanded_terms"]
                if isinstance(expanded, list) and len(expanded) > 0:
                    logger.info(f"Claude 키워드 확장 성공: {expanded}")
                    return expanded

        except Exception as e:
            logger.error(f"Claude 키워드 확장 중 오류: {e}")

        # 실패 시 빈 리스트 반환 (하드코딩된 확장 제거)
        logger.warning("Claude 키워드 확장 실패, fallback으로 빈 관련어 반환")
        return []

    def expand_keywords_with_claude(self, keywords: List[str]) -> List[str]:
        """Claude를 사용하여 키워드 확장 (동기 래퍼) - 간소화 버전"""
        # 현재는 Claude 연동 문제로 인해 빈 리스트 반환
        # TODO: Claude 연결이 안정화되면 실제 확장 로직 활성화
        return []

    def expand_keywords_fallback(self, keywords: List[str]) -> List[str]:
        """키워드 확장 fallback (Claude 실패시 빈 리스트 반환)"""
        return []  # Claude 실패시 관련어 없이 원본 키워드만 사용

    def expand_keywords(self, keywords: List[str]) -> List[str]:
        """키워드 확장 (실제 Claude 사용)"""
        try:
            logger.info(f"실제 Claude 키워드 확장 시도: {keywords}")
            
            # 실제 Claude API 호출
            expanded = expand_keywords_with_claude(keywords)
            
            if expanded:
                logger.info(f"Claude 키워드 확장 성공: {keywords} -> {expanded}")
                return expanded
            else:
                logger.warning("Claude 키워드 확장 결과가 없어 폴백 사용")
                return self.expand_keywords_fallback(keywords)
                
        except Exception as e:
            logger.error(f"Claude 키워드 확장 실패: {e}, fallback 사용")
            return self.expand_keywords_fallback(keywords)

    async def infer_category_async(self, query: str, keywords: List[str]) -> Optional[str]:
        """카테고리 추론 (Claude 기반) - 비동기"""
        try:
            # MCP를 통해 Claude에게 카테고리 추론 요청
            prompt = f"""
다음 검색 쿼리와 키워드를 분석하여 뉴스 카테고리를 추론해주세요.

검색 쿼리: {query}
추출된 키워드: {', '.join(keywords)}

가능한 카테고리:
- 정치 (politics)
- 경제/재정 (economy) 
- 사회 (society)
- 국제 (international)
- 문화/연예 (culture)
- 스포츠 (sports)
- IT/과학 (technology)
- 건강/의료 (health)

다음 형식으로 응답해주세요 (JSON 형태):
{{
    "category": "추론된_카테고리",
    "confidence": 0.0-1.0
}}

조건:
1. confidence가 0.7 이상인 경우에만 카테고리 반환
2. 확신이 없으면 null 반환
"""

            result = await self.call_tool("infer_category", {
                "prompt": prompt,
                "query": query,
                "keywords": keywords
            })

            if result and isinstance(result, dict):
                category = result.get("category")
                confidence = result.get("confidence", 0.0)

                if category and confidence >= 0.7:
                    logger.info(f"Claude 카테고리 추론 성공: {category} (신뢰도: {confidence})")
                    return category

        except Exception as e:
            logger.warning(f"Claude 카테고리 추론 실패: {e}")

        # 실패 시 None 반환 (하드코딩된 fallback 제거)
        logger.warning("카테고리 추론 실패 - 일반 검색으로 진행")
        return None

    def infer_category(self, query: str, keywords: List[str]) -> Optional[str]:
        """카테고리 추론 (실제 Claude 사용)"""
        try:
            logger.info(f"실제 Claude 카테고리 추론 시도: {query}, 키워드: {keywords}")
            
            # 실제 Claude API 호출
            category = infer_category_with_claude(query, keywords)
            
            if category:
                logger.info(f"Claude 카테고리 추론 성공: {query} -> {category}")
                return category
            else:
                logger.warning("Claude 카테고리 추론 결과가 없음")
                return None
                
        except Exception as e:
            logger.error(f"Claude 카테고리 추론 실패: {e}")
            return None

    async def extract_time_condition_async(self, query: str) -> Optional[str]:
        """시간 조건 추출 (Claude 기반) - 비동기"""
        try:
            # MCP를 통해 Claude에게 시간 조건 추출 요청
            prompt = f"""
다음 검색 쿼리에서 시간/날짜 조건을 추출해주세요.

검색 쿼리: {query}

추출할 시간 조건들:
- 오늘, 어제, 이번 주, 지난주, 이번 달, 지난달
- 최근 N일, N주, N개월
- 구체적인 날짜
- 기간 (from~to)

다음 형식으로 응답해주세요 (JSON 형태):
{{
    "time_condition": "추출된_시간_조건",
    "confidence": 0.0-1.0
}}

조건:
1. confidence가 0.7 이상인 경우에만 시간 조건 반환
2. 시간 관련 표현이 없으면 null 반환
"""

            result = await self.call_tool("extract_time", {
                "prompt": prompt,
                "query": query
            })

            if result and isinstance(result, dict):
                time_condition = result.get("time_condition")
                confidence = result.get("confidence", 0.0)

                if time_condition and confidence >= 0.7:
                    logger.info(f"Claude 시간 조건 추출 성공: {time_condition} (신뢰도: {confidence})")
                    return time_condition

        except Exception as e:
            logger.warning(f"Claude 시간 조건 추출 실패: {e}")

        # 실패 시 None 반환 (하드코딩된 fallback 제거)
        return None

    def extract_time_condition(self, query: str) -> Optional[str]:
        """시간 조건 추출 (실제 Claude 사용)"""
        try:
            logger.info(f"실제 Claude 시간 조건 추출 시도: {query}")
            
            # 실제 Claude API 호출
            time_condition = extract_time_condition_with_claude(query)
            
            if time_condition:
                logger.info(f"Claude 시간 조건 추출 성공: {query} -> {time_condition}")
                return time_condition
            else:
                logger.info("Claude 시간 조건 없음")
                return None
                
        except Exception as e:
            logger.error(f"Claude 시간 조건 추출 실패: {e}")
            return None
        """시간 조건 추출 (Claude 기반)"""
        try:
            # MCP를 통해 Claude에게 시간 조건 추론 요청
            prompt = f"""
다음 검색 쿼리에서 시간 조건을 추출해주세요.

검색 쿼리: {query}

가능한 시간 조건: today, week, month, recent

다음 형식으로 응답해주세요 (JSON 형태):
{{
    "time_condition": "추출된_시간조건" or null,
    "confidence": 0.0-1.0
}}

조건:
1. 명확한 시간 표현이 있는 경우에만 반환
2. 애매한 경우 null 반환
3. confidence가 0.7 이상인 경우에만 반환

예시:
- "오늘 뉴스" → today
- "최근 트럼프" → recent
- "이번주 경제" → week
- "트럼프" → null (시간 조건 없음)
"""

            result = asyncio.run(self.call_tool("extract_time", {
                "prompt": prompt,
                "query": query
            }))

            if result and isinstance(result, dict):
                time_condition = result.get("time_condition")
                confidence = result.get("confidence", 0.0)

                if time_condition and confidence >= 0.7:
                    logger.info(f"Claude 시간 조건 추출 성공: {time_condition} (신뢰도: {confidence})")
                    return time_condition

        except Exception as e:
            logger.warning(f"Claude 시간 조건 추출 실패: {e}")

        # 실패 시 None 반환 (하드코딩된 fallback 제거)
        return None

    async def analyze_intent_async(self, query: str) -> str:
        """검색 의도 분석 (Claude 기반) - 비동기"""
        try:
            # MCP를 통해 Claude에게 의도 분석 요청
            prompt = f"""
다음 검색 쿼리의 의도를 분석해주세요.

검색 쿼리: {query}

가능한 의도: recent, detailed, summary, general

다음 형식으로 응답해주세요 (JSON 형태):
{{
    "intent": "분석된_의도",
    "confidence": 0.0-1.0
}}

의도 정의:
- recent: 최신/최근 뉴스를 원함
- detailed: 상세한/분석적인 정보를 원함
- summary: 요약/간단한 정보를 원함
- general: 일반적인 검색

조건:
1. confidence가 0.6 이상인 경우에만 해당 의도 반환
2. 그 외에는 general 반환
"""

            result = await self.call_tool("analyze_intent", {
                "prompt": prompt,
                "query": query
            })

            if result and isinstance(result, dict):
                intent = result.get("intent", "general")
                confidence = result.get("confidence", 0.0)

                if confidence >= 0.6:
                    logger.info(f"Claude 의도 분석 성공: {intent} (신뢰도: {confidence})")
                    return intent

        except Exception as e:
            logger.warning(f"Claude 의도 분석 실패: {e}")

        # 실패 시 일반 검색으로 처리
        return "general"

    def analyze_intent(self, prompt, query):
        """의도 분석 (실제 Claude 사용)"""
        try:
            logger.info(f"실제 Claude 의도 분석 시도: {query}")
            
            # 실제 Claude API 호출
            intent_result = analyze_intent_with_claude(query)
            
            if intent_result:
                logger.info(f"Claude 의도 분석 성공: {intent_result}")
                return intent_result
            else:
                logger.warning("Claude 의도 분석 결과가 없어 폴백 사용")
                return self._fallback_analyze_intent(query)
                
        except Exception as e:
            logger.error(f"Claude 의도 분석 실패: {e}, 폴백 사용")
            return self._fallback_analyze_intent(query)

    def search_by_keywords(self, collection, keywords: List[str]) -> List[Dict[str, Any]]:
        """키워드로 검색 - Python 레벨에서 필터링"""
        if not keywords:
            return []

        # 모든 문서를 가져와서 Python에서 필터링 (모든 필드 포함)
        all_docs = list(collection.find({}, {
            "title": 1, 
            "summary": 1, 
            "summary1": 1, 
            "summary3": 1,
            "link": 1, 
            "published": 1
        }))
        matched_docs = []

        for doc in all_docs:
            title = doc.get('title', '').lower()
            summary = doc.get('summary', '').lower()
            summary3 = doc.get('summary3', '').lower()
            
            # 키워드 중 하나라도 제목, 기본요약, 3줄요약에 포함되면 매치
            for keyword in keywords:
                keyword_lower = keyword.lower()
                if keyword_lower in title or keyword_lower in summary or keyword_lower in summary3:
                    matched_docs.append(doc)
                    break  # 하나 매치되면 중복 방지를 위해 break

        # ObjectId 변환
        for result in matched_docs:
            if '_id' in result:
                result['_id'] = str(result['_id'])

        return matched_docs[:50]  # 최대 50개만 반환

    def search_by_category(self, collection, category: str) -> List[Dict[str, Any]]:
        """카테고리로 검색"""
        if not category:
            return []

        results = list(collection.find({
            "$or": [
                {"category": {"$regex": f".*{category}.*", "$options": "i"}},
                {"title": {"$regex": f".*{category}.*", "$options": "i"}},
                {"summary": {"$regex": f".*{category}.*", "$options": "i"}}
            ]
        }).limit(20))

        # ObjectId 변환
        for result in results:
            if '_id' in result:
                result['_id'] = str(result['_id'])

        return results

    def filter_by_time(self, results: List[Dict[str, Any]], time_filter: str) -> List[Dict[str, Any]]:
        """시간 조건으로 필터링"""
        from datetime import datetime, timedelta

        if not time_filter or time_filter == "recent":
            # 최신 순으로 정렬만
            return sorted(results, key=lambda x: x.get('published', ''), reverse=True)

        # 시간 필터링은 나중에 구현 (현재는 최신순만)
        return sorted(results, key=lambda x: x.get('published', ''), reverse=True)

    def deduplicate_and_score(self, results: List[Dict[str, Any]], analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """중복 제거 및 관련도 점수 계산"""
        unique_results = {}

        for article in results:
            link = article.get('link', '')
            if not link:
                continue

            if link in unique_results:
                # 중복된 기사는 점수 누적
                unique_results[link]['relevance_score'] += 1
            else:
                # 새 기사는 관련도 점수 계산
                score = self.calculate_relevance_score(article, analysis)
                article['relevance_score'] = score
                unique_results[link] = article

        return list(unique_results.values())

    def calculate_relevance_score(self, article: Dict[str, Any], analysis: Dict[str, Any]) -> float:
        """기사의 관련도 점수 계산"""
        score = 0.0

        title = article.get('title', '').lower()
        summary = article.get('summary', '').lower()
        content = title + ' ' + summary

        # 핵심 키워드 매칭 (높은 점수)
        for keyword in analysis.get('keywords', []):
            if keyword.lower() in content:
                if keyword.lower() in title:
                    score += 3.0  # 제목에 있으면 높은 점수
                else:
                    score += 1.5  # 요약에 있으면 중간 점수

        # 관련 용어 매칭 (낮은 점수)
        for term in analysis.get('related_terms', []):
            if term.lower() in content:
                if term.lower() in title:
                    score += 1.0
                else:
                    score += 0.5

        # 카테고리 매칭
        if analysis.get('category'):
            category = analysis['category'].lower()
            if category in content:
                score += 2.0

        return score

    async def start_mcp_server(self):
        """MCP 서버 프로세스 시작"""
        try:
            if self.process and self.process.returncode is None:
                logger.info("MCP 서버가 이미 실행 중입니다")
                return True

            logger.info("MCP 서버 시작 중...")

            # 환경 변수 설정
            env = os.environ.copy()
            env["MONGO_URI"] = "mongodb://localhost:27017/"
            env["PYTHONPATH"] = "/home/kjw8684/src/graduate/smart-news-project"

            # 기존 프로세스 정리
            if self.process:
                try:
                    self.process.terminate()
                    await asyncio.sleep(1)  # 프로세스 종료 대기
                except:
                    pass

            # MCP 서버 프로세스 시작 (새로운 이벤트 루프에서)
            self.process = await asyncio.create_subprocess_exec(
                "python3", self.mcp_server_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env
            )

            # 서버 준비 대기
            await asyncio.sleep(2)

            # 초기화 요청
            init_request = {
                "jsonrpc": "2.0",
                "id": self.get_next_request_id(),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "smart-news-client",
                        "version": "1.0.0"
                    }
                }
            }

            # 초기화 요청 전송
            await self.send_request(init_request)
            response = await self.read_response()

            if response and "result" in response:
                logger.info("✅ MCP 서버 초기화 성공")
                return True
            else:
                logger.error(f"❌ MCP 서버 초기화 실패: {response}")
                return False

        except Exception as e:
            logger.error(f"MCP 서버 시작 중 오류: {e}")
            # 프로세스 정리
            if self.process:
                try:
                    self.process.terminate()
                    self.process = None
                except:
                    pass
            return False

    async def send_request(self, request: Dict[str, Any]):
        """MCP 서버에 요청 전송"""
        try:
            if not self.process or not self.process.stdin:
                raise Exception("MCP 서버가 시작되지 않았습니다")

            request_json = json.dumps(request, ensure_ascii=False) + "\n"
            self.process.stdin.write(request_json.encode('utf-8'))
            await self.process.stdin.drain()

        except Exception as e:
            logger.error(f"요청 전송 중 오류: {e}")
            raise

    async def read_response(self) -> Optional[Dict[str, Any]]:
        """MCP 서버에서 응답 읽기"""
        try:
            if not self.process or not self.process.stdout:
                raise Exception("MCP 서버가 시작되지 않았습니다")

            # 타임아웃과 함께 응답 읽기
            response_line = await asyncio.wait_for(
                self.process.stdout.readline(),
                timeout=30.0
            )

            if not response_line:
                return None

            response_text = response_line.decode('utf-8').strip()
            if not response_text:
                return None

            return json.loads(response_text)

        except asyncio.TimeoutError:
            logger.error("MCP 서버 응답 타임아웃")
            return None
        except Exception as e:
            logger.error(f"응답 읽기 중 오류: {e}")
            return None

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """MCP 도구 호출"""
        try:
            logger.info(f"MCP 도구 호출: {tool_name}, 인자: {arguments}")

            # MCP 서버 시작 (필요시)
            if not await self.start_mcp_server():
                raise Exception("MCP 서버 시작 실패")

            # 도구 호출 요청
            tool_request = {
                "jsonrpc": "2.0",
                "id": self.get_next_request_id(),
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments
                }
            }

            # 요청 전송 및 응답 받기
            await self.send_request(tool_request)
            response = await self.read_response()

            if not response:
                raise Exception("MCP 서버 응답이 없습니다")

            if "error" in response:
                raise Exception(f"MCP 도구 오류: {response['error']}")

            logger.info(f"✅ MCP 도구 호출 성공: {tool_name}")
            return response.get("result", {})

        except Exception as e:
            logger.error(f"MCP 도구 호출 실패 ({tool_name}): {e}")
            raise

    async def search_news(self, query: str, limit: int = 20, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """뉴스 검색 (MCP 도구 사용) - 의미 기반 지능형 검색"""
        try:
            # 1. Claude를 활용한 자연어 분석 및 의도 파악
            search_analysis = self.analyze_search_intent(query)  # 동기 버전 사용
            logger.info(f"Claude MCP 분석 결과: {search_analysis}")

            # 2. MongoDB 연결
            from pymongo import MongoClient
            import os

            MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
            DATABASE_NAME = "news_db"
            COLLECTION_NAME = "rss_articles"

            client = MongoClient(MONGO_URI)
            db = client[DATABASE_NAME]
            collection = db[COLLECTION_NAME]

            # 3. 다단계 검색 전략
            all_results = []

            # 3-1. 직접 키워드 검색
            if search_analysis["keywords"]:
                keyword_results = self.search_by_keywords(collection, search_analysis["keywords"])
                all_results.extend(keyword_results)
                logger.info(f"키워드 검색 결과: {len(keyword_results)}개")

            # 3-2. 의미적 확장 검색 (관련 키워드)
            if search_analysis["related_terms"]:
                related_results = self.search_by_keywords(collection, search_analysis["related_terms"])
                all_results.extend(related_results)
                logger.info(f"관련 용어 검색 결과: {len(related_results)}개")

            # 3-3. 카테고리 기반 검색
            if search_analysis["category"]:
                category_results = self.search_by_category(collection, search_analysis["category"])
                all_results.extend(category_results)
                logger.info(f"카테고리 검색 결과: {len(category_results)}개")

            # 3-4. 시간 기반 필터링
            if search_analysis["time_filter"]:
                all_results = self.filter_by_time(all_results, search_analysis["time_filter"])

            # 4. 중복 제거 및 관련도 점수 계산
            unique_results = self.deduplicate_and_score(all_results, search_analysis)

            # 5. 관련도 순으로 정렬
            unique_results.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

            # 6. 상위 결과 반환
            final_results = unique_results[:limit]

            logger.info(f"MCP 지능형 검색 완료: {len(final_results)}개 관련 기사")
            return final_results

        except Exception as e:
            logger.error(f"MCP 뉴스 검색 실패: {e}")
            return []

    async def get_news_stats(self) -> Dict[str, Any]:
        """뉴스 통계 조회 (MCP 도구 사용)"""
        try:
            result = await self.call_tool("get_news_stats", {})
            return result

        except Exception as e:
            logger.error(f"MCP 뉴스 통계 조회 실패: {e}")
            return {}

    async def get_recent_news(self, limit: int = 10) -> List[Dict[str, Any]]:
        """최신 뉴스 조회 (MCP 도구 사용)"""
        try:
            result = await self.call_tool("get_recent_news", {"limit": limit})
            return [result]

        except Exception as e:
            logger.error(f"MCP 최신 뉴스 조회 실패: {e}")
            return []

    async def stop_server(self):
        """MCP 서버 중지"""
        try:
            if self.process:
                self.process.terminate()
                await self.process.wait()
                logger.info("MCP 서버 중지됨")

        except Exception as e:
            logger.error(f"MCP 서버 중지 중 오류: {e}")

    def __del__(self):
        """소멸자에서 서버 정리"""
        if hasattr(self, 'process') and self.process:
            try:
                self.process.terminate()
            except:
                pass

# 전역 MCP 클라이언트 인스턴스
mcp_client = RealMCPClient()

# 기존 함수들과의 호환성을 위한 래퍼 함수들
async def search_articles_by_mcp_async(query: str) -> List[Dict[str, Any]]:
    """비동기 MCP 검색"""
    return await mcp_client.search_news(query)

def search_articles_by_mcp_sync(query: str) -> List[Dict[str, Any]]:
    """동기 MCP 검색 (기존 코드 호환성)"""
    try:
        # 새로운 이벤트 루프에서 실행
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            return loop.run_until_complete(mcp_client.search_news(query))
        finally:
            loop.close()

    except Exception as e:
        logger.error(f"동기 MCP 검색 실패: {e}")
        return []

def is_mcp_server_available() -> bool:
    """MCP 서버 사용 가능 여부 확인"""
    try:
        # MCP 서버 파일 존재 여부 확인
        return os.path.exists(os.path.join(
            os.path.dirname(__file__),
            "..",
            "mcp_server",
            "real_mcp_server.py"
        ))
    except:
        return False

def get_mcp_server_status() -> Dict[str, Any]:
    """MCP 서버 상태 정보"""
    return {
        "available": is_mcp_server_available(),
        "type": "Real MCP Protocol",
        "server": "smart-news-mcp",
        "version": "1.0.0"
    }
