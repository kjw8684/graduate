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
        """AI를 활용한 키워드 확장 (현재는 Claude 연결 대기 중)"""
        try:
            logger.info(f"AI 키워드 확장 요청: {keywords}")
            
            # TODO: 여기서 실제 Claude API 호출 구현
            # 현재는 임시로 빈 리스트 반환 (Claude 연결시 구현 예정)
            
            logger.info("Claude 연결 대기 중 - 키워드 확장 없이 원본 사용")
            return []  # Claude 연결시까지 빈 확장어 반환
            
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
                # Claude를 통한 카테고리 추론 (현재는 스텁)
                prompt = arguments.get("prompt", "")
                query = arguments.get("query", "")
                keywords = arguments.get("keywords", [])
                
                logger.info(f"카테고리 추론 요청 - 쿼리: {query}, 키워드: {keywords}")
                
                # 실제로는 Claude API를 호출해야 하지만, 현재는 스텁으로 구현
                # TODO: Claude API 연동 시 실제 추론 로직으로 교체
                category_result = {
                    "category": None,  # Claude가 분석한 카테고리
                    "confidence": 0.5  # 신뢰도
                }
                
                return category_result
                
            elif tool_name == "extract_time":
                # Claude를 통한 시간 조건 추출 (현재는 스텁)
                prompt = arguments.get("prompt", "")
                query = arguments.get("query", "")
                
                logger.info(f"시간 조건 추출 요청 - 쿼리: {query}")
                
                # 실제로는 Claude API를 호출해야 하지만, 현재는 스텁으로 구현
                # TODO: Claude API 연동 시 실제 추출 로직으로 교체
                time_result = {
                    "time_condition": None,  # Claude가 추출한 시간 조건
                    "confidence": 0.5  # 신뢰도
                }
                
                return time_result
                
            elif tool_name == "analyze_intent":
                # Claude를 통한 의도 분석 (현재는 스텁)
                prompt = arguments.get("prompt", "")
                query = arguments.get("query", "")
                
                logger.info(f"의도 분석 요청 - 쿼리: {query}")
                
                # 실제로는 Claude API를 호출해야 하지만, 현재는 스텁으로 구현
                # TODO: Claude API 연동 시 실제 분석 로직으로 교체
                intent_result = {
                    "intent": "general",  # Claude가 분석한 의도
                    "confidence": 0.5  # 신뢰도
                }
                
                return intent_result
                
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
    asyncio.run(main())
