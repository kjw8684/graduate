import os
import threading
import time
from urllib.parse import unquote
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Body, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pymongo import MongoClient
from dotenv import load_dotenv
from pull_data import search_articles_by_keyword, search_articles_by_vector, search_articles_by_real_mcp
from data import process_rss_feed
from auth import (
    create_user, authenticate_user, create_access_token, verify_token,
    save_search_history, get_search_history, get_user_by_email,
    update_last_viewed_index, get_last_viewed_index
)
from typing import Optional

# 환경 변수 로드
load_dotenv()

# MongoDB 연결 설정
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DATABASE_NAME = "news_db"
COLLECTION_NAME = "rss_articles"

# MongoDB 클라이언트 초기화
client = MongoClient(MONGO_URI)
db = client[DATABASE_NAME]
collection = db[COLLECTION_NAME]

# FastAPI 앱 초기화
app = FastAPI()

# HTTP Bearer 스키마 초기화
security = HTTPBearer()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 모든 도메인에서 접근 허용
    allow_credentials=True,
    allow_methods=["*"],  # 모든 HTTP 메서드 허용
    allow_headers=["*"],  # 모든 헤더 허용
)

# RSS 피드 URL 목록
RSS_URLS = [
    "https://www.yna.co.kr/rss/news.xml",  # 연합뉴스TV
]

class SearchRequest(BaseModel):
    keyword: str
    summary_type: int = 3  # 기본값은 3 (3줄 요약 - 가장 상세함)
    search_type: str = "text"  # text 또는 vector

class UserRegister(BaseModel):
    email: str
    password: str
    name: str

class UserLogin(BaseModel):
    email: str
    password: str

# 토큰 검증 의존성
def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization:
        return None
    
    try:
        # Bearer 토큰에서 실제 토큰 추출
        token = authorization.replace("Bearer ", "")
        email = verify_token(token)
        if email:
            return get_user_by_email(email)
    except Exception as e:
        print(f"토큰 검증 오류: {e}")
    
    return None

@app.post("/register")
def register_user(user_data: UserRegister):
    """사용자 회원가입"""
    try:
        if create_user(user_data.email, user_data.password, user_data.name):
            return {"message": "회원가입이 성공적으로 완료되었습니다."}
        else:
            raise HTTPException(status_code=400, detail="이미 존재하는 이메일입니다.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"회원가입 중 오류 발생: {e}")

@app.post("/login")
def login_user(user_data: UserLogin):
    """사용자 로그인"""
    try:
        user = authenticate_user(user_data.email, user_data.password)
        if user:
            token = create_access_token(data={"sub": user["email"]})
            return {
                "access_token": token,
                "token_type": "bearer",
                "user": {
                    "email": user["email"],
                    "name": user["name"]
                }
            }
        else:
            raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"로그인 중 오류 발생: {e}")

@app.get("/user/history")
def get_user_search_history(current_user=Depends(get_current_user)):
    """사용자 검색 기록 조회"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    
    try:
        history = get_search_history(current_user["email"])
        # MongoDB ObjectId를 문자열로 변환
        for item in history:
            item["_id"] = str(item["_id"])
        return {"history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"검색 기록 조회 중 오류 발생: {e}")

@app.get("/user/last-viewed/{keyword}")
def get_last_viewed_position(keyword: str, current_user=Depends(get_current_user)):
    """특정 키워드에 대한 마지막으로 본 위치 조회"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    
    try:
        from urllib.parse import unquote
        decoded_keyword = unquote(keyword)
        last_index = get_last_viewed_index(current_user["email"], decoded_keyword)
        return {"last_viewed_index": last_index}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"마지막 조회 위치 조회 중 오류 발생: {e}")

@app.post("/user/update-viewed")
def update_viewed_position(request: dict, current_user=Depends(get_current_user)):
    """마지막으로 본 기사 위치 업데이트"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    
    try:
        keyword = request.get("keyword")
        index = request.get("index", 0)
        
        if not keyword:
            raise HTTPException(status_code=400, detail="키워드가 필요합니다.")
        
        update_last_viewed_index(current_user["email"], keyword, index)
        return {"message": "마지막 조회 위치가 업데이트되었습니다."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"마지막 조회 위치 업데이트 중 오류 발생: {e}")

@app.post("/search")
def search_articles(request: SearchRequest, current_user=Depends(get_current_user)):
    """키워드로 MongoDB에서 데이터를 검색"""
    try:
        decoded_keyword = unquote(request.keyword)
        
        # 검색 수행
        if request.search_type == "mcp":
            # 진짜 MCP 검색: Claude Desktop MCP 프로토콜 사용
            results = search_articles_by_real_mcp(decoded_keyword)
        else:
            # 의미기반 검색 (기존 벡터 검색)
            results = search_articles_by_vector(decoded_keyword)
        
        articles = []
        for article in results:
            if request.summary_type == 3:
                summary = article.get("summary3")
            elif request.summary_type == 1:
                summary = article.get("summary1")
            else:  # 기본 요약
                summary = article.get("summary")

            # 결과를 리스트에 추가
            articles.append({
                "title": article.get("title"),
                "link": article.get("link"),
                "published": article.get("published"),
                "summary": summary,
            })
        
        # 마지막으로 본 위치 조회
        last_viewed_index = 0
        if current_user:
            last_viewed_index = get_last_viewed_index(current_user["email"], decoded_keyword)
            # 검색 기록 저장
            save_search_history(current_user["email"], decoded_keyword, len(articles), last_viewed_index)
        
        return {
            "articles": articles,
            "last_viewed_index": last_viewed_index
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"데이터 검색 중 오류 발생: {e}")


@app.get("/api/check-mcp-connection")
async def check_mcp_connection():
    """진짜 MCP 서버 연결 상태 확인 (인증 불필요)"""
    try:
        # 진짜 MCP 클라이언트 상태 확인
        from real_mcp_client import is_mcp_server_available, get_mcp_server_status
        
        if is_mcp_server_available():
            # 실제 MCP 서버 테스트
            from real_mcp_client import mcp_client
            
            try:
                # MCP 서버 시작 테스트
                success = await mcp_client.start_mcp_server()
                if success:
                    status = get_mcp_server_status()
                    return {
                        "available": True,
                        "message": "진짜 MCP 서버 연결 성공",
                        "status": status
                    }
                else:
                    return {
                        "available": False,
                        "message": "MCP 서버 시작 실패"
                    }
            except Exception as test_error:
                return {
                    "available": False,
                    "message": f"MCP 서버 테스트 실패: {test_error}"
                }
        else:
            return {
                "available": False,
                "message": "MCP 서버 파일을 찾을 수 없습니다"
            }
    
    except Exception as e:
        print(f"MCP 연결 확인 중 오류: {e}")
        return {
            "available": False,
            "message": f"MCP 서버 연결 확인 중 오류: {e}"
        }

@app.get("/")
def root():
    """기본 엔드포인트"""
    return {"message": "FastAPI 서버가 실행 중입니다."}

if __name__ == "__main__":
    import uvicorn
    from real_mcp_client import mcp_client
    
    # 서버 시작
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)