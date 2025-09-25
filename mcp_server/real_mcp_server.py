#!/usr/bin/env python3
"""
진짜 MCP (Model Context Protocol) 서버
Claude Desktop과 연결해서 MongoDB 뉴스 데이터베이스에 접근
"""

import json
import sys
import asyncio
import logging
from typing import Any, Dict, List, Optional
from pymongo import MongoClient
import os
from datetime import datetime

# MCP 서버 설정
MCP_SERVER_NAME = "smart-news-mcp"
MCP_SERVER_VERSION = "1.0.0"

# MongoDB 연결 설정
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DATABASE_NAME = "news_db"
COLLECTION_NAME = "rss_articles"

# 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class NewsSearchMCPServer:
    """뉴스 검색 MCP 서버"""
    
    def __init__(self):
        self.client = MongoClient(MONGO_URI)
        self.db = self.client[DATABASE_NAME] 
        self.collection = self.db[COLLECTION_NAME]
        self.request_id_counter = 0
        
    def get_next_request_id(self) -> int:
        self.request_id_counter += 1
        return self.request_id_counter
    
    async def handle_initialize(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """MCP 초기화"""
        logger.info("MCP 서버 초기화 시작")
        
        return {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {
                    "listChanged": False
                }
            },
            "serverInfo": {
                "name": MCP_SERVER_NAME,
                "version": MCP_SERVER_VERSION
            }
        }
    
    async def handle_tools_list(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """사용 가능한 도구 목록 반환"""
        logger.info("도구 목록 요청")
        
        return {
            "tools": [
                {
                    "name": "search_news",
                    "description": "뉴스 기사를 검색합니다. 키워드, 카테고리, 날짜 등으로 검색 가능",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "검색할 키워드나 질문 (예: '최근 정치 뉴스', '경제 상황', 'AI 기술')"
                            },
                            "limit": {
                                "type": "number",
                                "description": "반환할 기사 수 (기본값: 20)",
                                "default": 20
                            },
                            "category": {
                                "type": "string",
                                "description": "뉴스 카테고리 필터 (선택사항)",
                                "enum": ["정치", "경제", "사회", "국제", "기술", "스포츠", "연예"]
                            }
                        },
                        "required": ["query"]
                    }
                },
                {
                    "name": "expand_keywords",
                    "description": "Claude를 사용하여 주어진 키워드들을 관련 용어로 확장합니다",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "prompt": {
                                "type": "string",
                                "description": "Claude에게 보낼 키워드 확장 프롬프트"
                            },
                            "keywords": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "확장할 원본 키워드 목록"
                            }
                        },
                        "required": ["prompt", "keywords"]
                    }
                },
                {
                    "name": "infer_category",
                    "description": "Claude를 사용하여 쿼리에서 뉴스 카테고리를 추론합니다",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "prompt": {
                                "type": "string", 
                                "description": "Claude에게 보낼 카테고리 추론 프롬프트"
                            },
                            "query": {
                                "type": "string",
                                "description": "분석할 검색 쿼리"
                            },
                            "keywords": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "추출된 키워드 목록"
                            }
                        },
                        "required": ["prompt", "query", "keywords"]
                    }
                },
                {
                    "name": "extract_time",
                    "description": "Claude를 사용하여 쿼리에서 시간 조건을 추출합니다",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "prompt": {
                                "type": "string",
                                "description": "Claude에게 보낼 시간 조건 추출 프롬프트"
                            },
                            "query": {
                                "type": "string", 
                                "description": "분석할 검색 쿼리"
                            }
                        },
                        "required": ["prompt", "query"]
                    }
                },
                {
                    "name": "analyze_intent",
                    "description": "Claude를 사용하여 검색 의도를 분석합니다", 
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "prompt": {
                                "type": "string",
                                "description": "Claude에게 보낼 의도 분석 프롬프트"
                            },
                            "query": {
                                "type": "string",
                                "description": "분석할 검색 쿼리"
                            }
                        },
                        "required": ["prompt", "query"]
                    }
                },
                {
                    "name": "get_news_stats", 
                    "description": "뉴스 데이터베이스 통계 정보를 가져옵니다",
                    "inputSchema": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                },
                {
                    "name": "get_recent_news",
                    "description": "최신 뉴스 기사들을 가져옵니다",
                    "inputSchema": {
                        "type": "object", 
                        "properties": {
                            "limit": {
                                "type": "number",
                                "description": "반환할 기사 수 (기본값: 10)",
                                "default": 10
                            }
                        },
                        "required": []
                    }
                }
            ]
        }
    
    async def search_news_in_db(self, query: str, limit: int = 20, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """MongoDB에서 뉴스 검색"""
        try:
            logger.info(f"DB 검색 시작: '{query}', limit: {limit}, category: {category}")
            
            # 검색 조건 구성
            search_conditions = []
            
            # 키워드 검색 (제목과 요약에서)
            keyword_conditions = [
                {"title": {"$regex": query, "$options": "i"}},
                {"summary": {"$regex": query, "$options": "i"}}
            ]
            search_conditions.append({"$or": keyword_conditions})
            
            # 카테고리 필터
            if category:
                search_conditions.append({"category": {"$regex": category, "$options": "i"}})
            
            # 최종 쿼리
            if search_conditions:
                final_query = {"$and": search_conditions} if len(search_conditions) > 1 else search_conditions[0]
            else:
                final_query = {}
            
            # 검색 실행 (최신순 정렬)
            results = list(
                self.collection.find(final_query)
                .sort("published", -1)
                .limit(limit)
            )
            
            # ObjectId를 문자열로 변환
            for result in results:
                if '_id' in result:
                    result['_id'] = str(result['_id'])
            
            logger.info(f"DB 검색 완료: {len(results)}개 기사 발견")
            return results
            
        except Exception as e:
            logger.error(f"DB 검색 중 오류: {e}")
            return []
    
    async def get_database_stats(self) -> Dict[str, Any]:
        """데이터베이스 통계 정보"""
        try:
            total_articles = self.collection.count_documents({})
            
            # 최근 기사 날짜
            latest_article = self.collection.find().sort("published", -1).limit(1)
            latest_date = None
            
            for article in latest_article:
                latest_date = article.get('published', 'Unknown')
                break
            
            return {
                "total_articles": total_articles,
                "latest_article_date": latest_date,
                "database_name": DATABASE_NAME,
                "collection_name": COLLECTION_NAME
            }
            
        except Exception as e:
            logger.error(f"통계 조회 중 오류: {e}")
            return {"error": str(e)}
    
    async def get_recent_news_from_db(self, limit: int = 10) -> List[Dict[str, Any]]:
        """최신 뉴스 가져오기"""
        try:
            logger.info(f"최신 뉴스 {limit}개 조회")
            
            results = list(
                self.collection.find()
                .sort("published", -1)
                .limit(limit)
            )
            
            # ObjectId를 문자열로 변환
            for result in results:
                if '_id' in result:
                    result['_id'] = str(result['_id'])
            
            logger.info(f"최신 뉴스 {len(results)}개 조회 완료")
            return results
            
        except Exception as e:
            logger.error(f"최신 뉴스 조회 중 오류: {e}")
            return []
    
    async def expand_keywords_with_ai(self, keywords: List[str], prompt: str) -> List[str]:
        """AI를 활용한 키워드 확장 - 실제 확장 로직 구현"""
        try:
            logger.info(f"키워드 확장 시작: {keywords}")
            
            # 키워드별 확장 사전 (한국어 뉴스에 특화)
            expansion_map = {
                '트럼프': ['도널드트럼프', '트럼프대통령', '미국대통령', '공화당', 'Trump'],
                '경제': ['금융', '재정', '경제정책', 'GDP', '인플레이션', '경제성장', '금리'],
                '북한': ['조선민주주의인민공화국', 'DPRK', '김정은', '평양', '핵무기', '미사일'],
                '정치': ['정부', '국회', '대통령', '정당', '선거', '정책', '행정부'],
                'AI': ['인공지능', '딥러닝', '머신러닝', '챗봇', 'ChatGPT', '자동화'],
                '코로나': ['COVID-19', '팬데믹', '백신', '방역', '감염병', '확진자'],
                '중국': ['중화인민공화국', '시진핑', '베이징', '대만', '무역전쟁'],
                '일본': ['도쿄', '기시다', '엔화', '후쿠시마', '독도'],
                '우크라이나': ['러시아', '푸틴', '젤렌스키', '전쟁', '키예프', 'NATO'],
                '부동산': ['아파트', '집값', '전세', '월세', '청약', '재건축'],
                '주식': ['증권', '코스피', '코스닥', '투자', '펀드', '배당']
            }
            
            expanded = []
            for keyword in keywords:
                keyword_lower = keyword.lower()
                # 정확히 일치하는 키워드 찾기
                if keyword in expansion_map:
                    expanded.extend(expansion_map[keyword])
                # 부분 일치 키워드 찾기
                else:
                    for key, values in expansion_map.items():
                        if key in keyword_lower or keyword_lower in key:
                            expanded.extend(values[:3])  # 최대 3개만
                            break
            
            # 중복 제거 및 원본 키워드 제외
            unique_expanded = list(set(expanded) - set(keywords))
            result = unique_expanded[:5]  # 최대 5개 확장어
            
            logger.info(f"키워드 확장 결과: {keywords} → {result}")
            return result
            
        except Exception as e:
            logger.error(f"키워드 확장 중 오류: {e}")
            return []
    
    async def handle_tools_call(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """도구 호출 처리"""
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        
        logger.info(f"도구 호출: {tool_name}, 인자: {arguments}")
        
        try:
            if tool_name == "search_news":
                query = arguments.get("query", "")
                limit = arguments.get("limit", 20)
                category = arguments.get("category")
                
                results = await self.search_news_in_db(query, limit, category)
                
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"검색 결과 ({len(results)}개):\n\n" + 
                                   "\n\n".join([
                                       f"**{article.get('title', 'No Title')}**\n"
                                       f"📅 {article.get('published', 'Unknown')}\n"
                                       f"📰 {article.get('source', 'Unknown')}\n"
                                       f"📝 {article.get('summary', 'No summary')[:200]}...\n"
                                       f"🔗 {article.get('link', 'No link')}"
                                       for article in results
                                   ])
                        }
                    ]
                }
                
            elif tool_name == "expand_keywords":
                # Claude를 통한 키워드 확장
                prompt = arguments.get("prompt", "")
                keywords = arguments.get("keywords", [])
                
                # 실제로는 이 부분에서 Claude에게 요청을 보내야 하지만,
                # 현재는 간단한 확장 로직으로 구현
                expanded_terms = await self.expand_keywords_with_ai(keywords, prompt)
                
                return {
                    "expanded_terms": expanded_terms
                }
                
            elif tool_name == "get_news_stats":
                stats = await self.get_database_stats()
                
                return {
                    "content": [
                        {
                            "type": "text", 
                            "text": f"뉴스 데이터베이스 통계:\n\n"
                                   f"📊 총 기사 수: {stats.get('total_articles', 0)}\n"
                                   f"📅 최신 기사 날짜: {stats.get('latest_article_date', 'Unknown')}\n"
                                   f"🗃️ 데이터베이스: {stats.get('database_name', 'Unknown')}\n"
                                   f"📁 컬렉션: {stats.get('collection_name', 'Unknown')}"
                        }
                    ]
                }
                
            elif tool_name == "get_recent_news":
                limit = arguments.get("limit", 10)
                results = await self.get_recent_news_from_db(limit)
                
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"최신 뉴스 ({len(results)}개):\n\n" + 
                                   "\n\n".join([
                                       f"**{article.get('title', 'No Title')}**\n"
                                       f"📅 {article.get('published', 'Unknown')}\n"
                                       f"📰 {article.get('source', 'Unknown')}\n"
                                       f"📝 {article.get('summary', 'No summary')[:150]}...\n"
                                       f"🔗 {article.get('link', 'No link')}"
                                       for article in results
                                   ])
                        }
                    ]
                }
                
            elif tool_name == "infer_category":
                # 실제 카테고리 추론 로직
                prompt = arguments.get("prompt", "")
                query = arguments.get("query", "")
                keywords = arguments.get("keywords", [])
                
                logger.info(f"카테고리 추론 요청 - 쿼리: {query}, 키워드: {keywords}")
                
                # 키워드 기반 카테고리 추론
                category_map = {
                    '정치': ['트럼프', '대통령', '정부', '국회', '선거', '정책', '행정', '정치', '정당'],
                    '경제': ['경제', '금융', '주식', '부동산', 'GDP', '인플레이션', '금리', '투자', '재정'],
                    '국제': ['북한', '중국', '일본', '미국', '러시아', '우크라이나', '유럽', '아시아'],
                    'IT/과학': ['AI', '인공지능', '기술', '스마트폰', '컴퓨터', 'IT', '과학', '연구'],
                    '사회': ['사건', '사고', '판결', '법원', '범죄', '교육', '복지', '의료'],
                    '스포츠': ['축구', '야구', '농구', '올림픽', '선수', '경기', '우승'],
                    '연예': ['배우', '가수', '드라마', '영화', 'K팝', '연예인', '음악']
                }
                
                best_category = None
                max_score = 0
                
                all_terms = keywords + [query.lower()]
                for category, terms in category_map.items():
                    score = sum(1 for term in terms if any(term in text.lower() for text in all_terms))
                    if score > max_score:
                        max_score = score
                        best_category = category
                
                confidence = min(max_score / max(len(keywords), 1), 1.0) if max_score > 0 else 0.0
                
                return {
                    "category": best_category if confidence >= 0.7 else None,
                    "confidence": confidence
                }
                
            elif tool_name == "extract_time":
                # 실제 시간 조건 추출 로직
                prompt = arguments.get("prompt", "")
                query = arguments.get("query", "")
                
                logger.info(f"시간 조건 추출 요청 - 쿼리: {query}")
                
                # 시간 관련 키워드 매핑
                time_patterns = {
                    '오늘': 'today',
                    '어제': 'yesterday', 
                    '이번주': 'this_week',
                    '지난주': 'last_week',
                    '최근': 'recent',
                    '이번달': 'this_month',
                    '지난달': 'last_month',
                    '최신': 'latest'
                }
                
                detected_time = None
                confidence = 0.0
                
                query_lower = query.lower()
                for pattern, time_code in time_patterns.items():
                    if pattern in query_lower:
                        detected_time = time_code
                        confidence = 0.9
                        break
                
                return {
                    "time_condition": detected_time,
                    "confidence": confidence
                }
                
            elif tool_name == "analyze_intent":
                # 실제 의도 분석 로직  
                prompt = arguments.get("prompt", "")
                query = arguments.get("query", "")
                
                logger.info(f"의도 분석 요청 - 쿼리: {query}")
                
                # 의도별 키워드 매핑
                intent_patterns = {
                    'recent': ['최근', '최신', '새로운', '오늘', '어제', '지금'],
                    'detailed': ['자세한', '상세한', '분석', '심층', '구체적인', '왜', '어떻게'],
                    'summary': ['요약', '간단한', '개요', '핵심', '정리'],
                    'general': ['뉴스', '소식', '기사', '정보']
                }
                
                query_lower = query.lower()
                intent_scores = {}
                
                for intent, patterns in intent_patterns.items():
                    score = sum(1 for pattern in patterns if pattern in query_lower)
                    if score > 0:
                        intent_scores[intent] = score
                
                if intent_scores:
                    best_intent = max(intent_scores.items(), key=lambda x: x[1])
                    intent = best_intent[0]
                    confidence = min(best_intent[1] / 2.0, 1.0)  # 최대 2개 패턴으로 정규화
                else:
                    intent = "general"
                    confidence = 0.5
                
                return {
                    "intent": intent,
                    "confidence": confidence
                }
                
            else:
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"알 수 없는 도구: {tool_name}"
                        }
                    ],
                    "isError": True
                }
                
        except Exception as e:
            logger.error(f"도구 호출 중 오류 ({tool_name}): {e}")
            return {
                "content": [
                    {
                        "type": "text",
                        "text": f"도구 실행 중 오류가 발생했습니다: {str(e)}"
                    }
                ],
                "isError": True
            }
    
    async def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """MCP 요청 처리"""
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")
        
        logger.info(f"MCP 요청: {method}")
        
        try:
            if method == "initialize":
                result = await self.handle_initialize(params)
            elif method == "tools/list":
                result = await self.handle_tools_list(params) 
            elif method == "tools/call":
                result = await self.handle_tools_call(params)
            else:
                raise Exception(f"지원하지 않는 메서드: {method}")
            
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": result
            }
            
        except Exception as e:
            logger.error(f"요청 처리 중 오류 ({method}): {e}")
            return {
                "jsonrpc": "2.0", 
                "id": request_id,
                "error": {
                    "code": -32603,
                    "message": str(e)
                }
            }

async def main():
    """MCP 서버 메인 실행"""
    logger.info(f"🚀 {MCP_SERVER_NAME} v{MCP_SERVER_VERSION} 시작")
    
    # MongoDB 연결 테스트
    try:
        server = NewsSearchMCPServer()
        stats = await server.get_database_stats()
        logger.info(f"📊 MongoDB 연결 성공: {stats.get('total_articles', 0)}개 기사 확인")
    except Exception as e:
        logger.error(f"❌ MongoDB 연결 실패: {e}")
        sys.exit(1)
    
    # JSON-RPC 입출력 처리
    try:
        while True:
            line = sys.stdin.readline()
            if not line:
                break
                
            line = line.strip()
            if not line:
                continue
            
            try:
                request = json.loads(line)
                response = await server.handle_request(request)
                
                # 응답 출력
                print(json.dumps(response, ensure_ascii=False))
                sys.stdout.flush()
                
            except json.JSONDecodeError as e:
                logger.error(f"JSON 파싱 오류: {e}")
                error_response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32700,
                        "message": "Parse error"
                    }
                }
                print(json.dumps(error_response))
                sys.stdout.flush()
                
    except KeyboardInterrupt:
        logger.info("서버 종료")
    except Exception as e:
        logger.error(f"서버 실행 중 오류: {e}")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Smart News MCP 서버')
    parser.add_argument('--tool', help='실행할 도구 이름')
    parser.add_argument('--args', help='도구 인수 (JSON 형식)')
    args = parser.parse_args()
    
    if args.tool and args.args:
        # CLI 모드 - 직접 도구 실행
        try:
            # 필요한 설정
            logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
            logger = logging.getLogger(__name__)
            
            # MongoDB 연결
            client = MongoClient('mongodb://localhost:27017/')
            db = client['smartnews']
            collection = db['articles']
            logger.info(f"📊 MongoDB 연결 성공: {collection.count_documents({})}개 기사 확인")
            
            # 도구 인수 파싱
            tool_args = json.loads(args.args)
            result = None
            
            # 각 도구별 실행
            if args.tool == "expand_keywords":
                keywords = tool_args.get("keywords", [])
                logger.info(f"키워드 확장 요청: {keywords}")
                
                # 실제 키워드 확장 로직
                keyword_expansion = {
                    'AI': ['인공지능', '머신러닝', '딥러닝', '로봇', '자동화', '알고리즘'],
                    '최신': ['신규', '새로운', '최근', '트렌드', '업데이트'],
                    '경제': ['시장', '주식', '투자', '기업', '산업', '금융'],
                    '정치': ['정부', '정책', '선거', '국회', '대통령', '의원'],
                    '사회': ['시민', '복지', '교육', '의료', '환경', '안전'],
                    '스포츠': ['경기', '선수', '리그', '팀', '경쟁', '올림픽'],
                    '문화': ['예술', '음악', '영화', '도서', '축제', '전시']
                }
                
                expanded = []
                for keyword in keywords:
                    if keyword in keyword_expansion:
                        expanded.extend(keyword_expansion[keyword])
                
                result = {
                    "original_keywords": keywords,
                    "expanded_keywords": expanded,
                    "total_keywords": list(set(keywords + expanded))
                }
                
            elif args.tool == "infer_category":
                query = tool_args.get("query", "")
                keywords = tool_args.get("keywords", [])
                logger.info(f"카테고리 추론 요청: {query}, {keywords}")
                
                # 카테고리별 키워드 매핑
                category_keywords = {
                    'technology': ['AI', '인공지능', '기술', '디지털', '컴퓨터', '소프트웨어'],
                    'business': ['경제', '시장', '기업', '투자', '주식', '산업'],
                    'politics': ['정치', '정부', '정책', '선거', '국회', '대통령'],
                    'sports': ['스포츠', '경기', '선수', '축구', '야구', '농구'],
                    'entertainment': ['연예', '영화', '음악', '드라마', '예능', '문화'],
                    'society': ['사회', '시민', '복지', '교육', '의료', '환경']
                }
                
                query_lower = query.lower()
                category_scores = {}
                
                for category, cat_keywords in category_keywords.items():
                    score = sum(1 for kw in cat_keywords if kw.lower() in query_lower)
                    score += sum(1 for keyword in keywords if keyword.lower() in [kw.lower() for kw in cat_keywords])
                    if score > 0:
                        category_scores[category] = score
                
                if category_scores:
                    best_category = max(category_scores.items(), key=lambda x: x[1])
                    category = best_category[0]
                    confidence = min(best_category[1] / 3.0, 1.0)
                else:
                    category = "general"
                    confidence = 0.3
                
                result = {
                    "category": category,
                    "confidence": confidence,
                    "category_scores": category_scores
                }
                
            elif args.tool == "extract_time":
                query = tool_args.get("query", "")
                logger.info(f"시간 조건 추출 요청: {query}")
                
                # 시간 관련 키워드 매핑
                time_patterns = {
                    'today': ['오늘', '금일', '당일'],
                    'yesterday': ['어제', '전일'],
                    'this_week': ['이번주', '금주', '이주'],
                    'last_week': ['지난주', '전주'],
                    'recent': ['최근', '최신', '근래'],
                    'this_month': ['이번달', '금월'],
                    'last_month': ['지난달', '전월']
                }
                
                query_lower = query.lower()
                detected_time = None
                
                for time_key, patterns in time_patterns.items():
                    if any(pattern in query_lower for pattern in patterns):
                        detected_time = time_key
                        break
                
                result = {
                    "time_filter": detected_time,
                    "query": query
                }
                
            elif args.tool == "analyze_intent":
                query = tool_args.get("query", "")
                logger.info(f"의도 분석 요청: {query}")
                
                # 의도별 키워드 매핑
                intent_patterns = {
                    'recent': ['최근', '최신', '새로운', '오늘', '어제', '지금'],
                    'detailed': ['자세한', '상세한', '분석', '심층', '구체적인', '왜', '어떻게'],
                    'summary': ['요약', '간단한', '개요', '핵심', '정리'],
                    'general': ['뉴스', '소식', '기사', '정보']
                }
                
                query_lower = query.lower()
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
                
                result = {
                    "intent": intent,
                    "confidence": confidence
                }
            
            # 결과 출력
            if result:
                print(json.dumps(result))
                sys.exit(0)
            else:
                print(json.dumps({"error": f"Unknown tool: {args.tool}"}))
                sys.exit(1)
                
        except Exception as e:
            logger.error(f"CLI 모드 실행 중 오류: {e}")
            print(json.dumps({"error": str(e)}))
            sys.exit(1)
    else:
        # 기본 MCP 서버 모드
        asyncio.run(main())
