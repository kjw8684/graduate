#!/usr/bin/env python3
"""
MCP 서버: 평문을 이해해서 검색 키워드를 추출하는 서버
"""

import json
import sys
import asyncio
import re
from typing import Any, Dict, List, Optional
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent


# MCP 서버 인스턴스 생성
server = Server("search-understanding-server")

# 간단한 평문 이해 로직 (실제로는 더 정교한 NLP나 LLM 사용 가능)
KEYWORD_PATTERNS = {
    "정치": ["정치", "대통령", "국회", "정부", "선거", "정책", "법안", "정당"],
    "경제": ["경제", "주식", "증시", "금리", "인플레이션", "GDP", "수출", "수입", "기업", "경기"],
    "사회": ["사회", "교육", "복지", "의료", "범죄", "사건", "사고", "시위", "갈등"],
    "국제": ["국제", "미국", "중국", "일본", "유럽", "외교", "무역", "전쟁", "협력", "갈등"],
    "기술": ["기술", "IT", "인공지능", "AI", "스마트폰", "컴퓨터", "소프트웨어", "하드웨어"],
    "스포츠": ["스포츠", "축구", "야구", "농구", "올림픽", "월드컵", "선수", "경기"],
    "연예": ["연예", "드라마", "영화", "가수", "배우", "K-pop", "예능", "방송"]
}

def understand_query(query: str) -> Dict[str, Any]:
    """평문을 분석해서 검색 의도와 키워드를 추출"""
    query_lower = query.lower()
    
    # 카테고리 분류
    detected_categories = []
    for category, keywords in KEYWORD_PATTERNS.items():
        for keyword in keywords:
            if keyword in query_lower:
                detected_categories.append(category)
                break
    
    # 키워드 추출 (간단한 패턴 매칭)
    extracted_keywords = []
    
    # 명사형 키워드 추출 (한국어 기준)
    korean_pattern = re.findall(r'[가-힣]+', query)
    for word in korean_pattern:
        if len(word) >= 2:  # 2글자 이상의 한국어만
            extracted_keywords.append(word)
    
    # 영어 키워드 추출
    english_pattern = re.findall(r'[a-zA-Z]+', query)
    for word in english_pattern:
        if len(word) >= 3:  # 3글자 이상의 영어만
            extracted_keywords.append(word)
    
    # 중복 제거
    extracted_keywords = list(set(extracted_keywords))
    
    # 검색 의도 분석
    search_intent = "general"
    if any(word in query_lower for word in ["최근", "새로운", "신규", "새", "최신"]):
        search_intent = "recent"
    elif any(word in query_lower for word in ["분석", "상세", "자세한", "깊이"]):
        search_intent = "detailed"
    elif any(word in query_lower for word in ["요약", "간단", "개요"]):
        search_intent = "summary"
    
    return {
        "original_query": query,
        "extracted_keywords": extracted_keywords,
        "detected_categories": detected_categories,
        "search_intent": search_intent,
        "suggested_search_terms": extracted_keywords[:5]  # 상위 5개만
    }

@server.list_tools()
async def list_tools() -> List[Tool]:
    """사용 가능한 도구 목록 반환"""
    return [
        Tool(
            name="understand_search_query",
            description="평문 검색어를 분석해서 검색 키워드와 의도를 추출합니다",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "분석할 평문 검색어"
                    }
                },
                "required": ["query"]
            }
        )
    ]

@server.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
    """도구 호출 처리"""
    if name == "understand_search_query":
        query = arguments.get("query", "")
        
        if not query:
            return [TextContent(
                type="text",
                text=json.dumps({"error": "검색어가 제공되지 않았습니다"}, ensure_ascii=False)
            )]
        
        try:
            result = understand_query(query)
            return [TextContent(
                type="text", 
                text=json.dumps(result, ensure_ascii=False, indent=2)
            )]
        except Exception as e:
            return [TextContent(
                type="text",
                text=json.dumps({"error": f"검색어 분석 중 오류 발생: {str(e)}"}, ensure_ascii=False)
            )]
    
    return [TextContent(
        type="text",
        text=json.dumps({"error": f"알 수 없는 도구: {name}"}, ensure_ascii=False)
    )]

async def main():
    """MCP 서버 실행"""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
