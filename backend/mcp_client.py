"""
MCP 클라이언트: MCP 서버와 통신해서 평문을 이해하고 검색 키워드를 추출
"""

import json
import subprocess
import asyncio
import os
from typing import Dict, List, Any, Optional


class MCPSearchClient:
    """MCP 검색 서버와 통신하는 클라이언트"""
    
    def __init__(self, mcp_server_path: str = None):
        self.mcp_server_path = mcp_server_path or os.path.join(
            os.path.dirname(__file__), "..", "mcp_server", "mcp_search_server.py"
        )
        self.process = None
    
    async def start_mcp_server(self):
        """MCP 서버 시작"""
        try:
            self.process = await asyncio.create_subprocess_exec(
                "python3", self.mcp_server_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            return True
        except Exception as e:
            return False
    
    async def stop_mcp_server(self):
        """MCP 서버 중지"""
        if self.process:
            self.process.terminate()
            await self.process.wait()
    
    async def send_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """MCP 서버로 요청 전송"""
        if not self.process:
            await self.start_mcp_server()
        
        try:
            request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": method,
                "params": params
            }
            
            request_json = json.dumps(request) + "\n"
            
            # 요청 전송
            self.process.stdin.write(request_json.encode())
            await self.process.stdin.drain()
            
            # 응답 수신
            response_line = await self.process.stdout.readline()
            response = json.loads(response_line.decode().strip())
            
            return response
        except Exception as e:
            print(f"❌ MCP 요청 실패: {e}")
            return {"error": str(e)}
    
    async def understand_query(self, query: str) -> Dict[str, Any]:
        """평문 검색어를 분석해서 키워드 추출"""
        try:
            # MCP 서버 초기화 요청
            init_response = await self.send_request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "news-search-client", "version": "1.0.0"}
            })
            
            if "error" in init_response:
                print(f"MCP 초기화 오류: {init_response['error']}")
                return self._fallback_understanding(query)
            
            # 도구 호출 요청
            tool_response = await self.send_request("tools/call", {
                "name": "understand_search_query",
                "arguments": {"query": query}
            })
            
            if "error" in tool_response:
                print(f"MCP 도구 호출 오류: {tool_response['error']}")
                return self._fallback_understanding(query)
            
            # 결과 파싱
            if "result" in tool_response and "content" in tool_response["result"]:
                content = tool_response["result"]["content"]
                if content and len(content) > 0:
                    result_text = content[0].get("text", "{}")
                    return json.loads(result_text)
            
            return self._fallback_understanding(query)
            
        except Exception as e:
            print(f"❌ MCP 평문 이해 실패: {e}")
            return self._fallback_understanding(query)
    
    def _fallback_understanding(self, query: str) -> Dict[str, Any]:
        """MCP 서버 실패 시 폴백 로직"""
        print("⚠️ MCP 서버 사용 불가, 폴백 로직 사용")
        
        # 간단한 키워드 추출
        keywords = []
        words = query.split()
        for word in words:
            if len(word.strip()) >= 2:
                keywords.append(word.strip())
        
        return {
            "original_query": query,
            "extracted_keywords": keywords,
            "detected_categories": [],
            "search_intent": "general",
            "suggested_search_terms": keywords[:3],
            "fallback": True
        }
    
    def sync_understand_query(self, query: str) -> Dict[str, Any]:
        """동기식 평문 이해 (백엔드에서 사용)"""
        try:
            # 새 이벤트 루프에서 실행
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(self.understand_query(query))
            loop.close()
            return result
        except Exception as e:
            print(f"❌ 동기식 MCP 호출 실패: {e}")
            return self._fallback_understanding(query)


# 전역 MCP 클라이언트 인스턴스
mcp_client = MCPSearchClient()


def understand_search_query(query: str) -> Dict[str, Any]:
    """평문 검색어를 이해해서 키워드를 추출하는 함수 (백엔드에서 사용)"""
    return mcp_client.sync_understand_query(query)
