import os
import threading
import time
from urllib.parse import unquote
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient
from dotenv import load_dotenv
from pull_data import search_articles_by_keyword
from data import process_rss_feed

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

# 일정 시간마다 데이터를 저장하는 함수
def periodic_data_fetch(interval=3600):
    """주기적으로 RSS 데이터를 가져와 MongoDB에 저장"""
    while True:
        print("RSS 데이터를 가져오는 중...")
        for rss_url in RSS_URLS:
            process_rss_feed(rss_url)
        print("RSS 데이터 저장 완료.")
        time.sleep(interval)

# 백그라운드 스레드로 데이터 저장 작업 실행
thread = threading.Thread(target=periodic_data_fetch, args=(3600,), daemon=True)
thread.start()

class SearchRequest(BaseModel):
    keyword: str
    summary_type: int = 0  # 기본값은 0 (기본 요약)

@app.post("/search")
def search_articles(request : SearchRequest):
    """키워드로 MongoDB에서 데이터를 검색"""
    try:
        results = search_articles_by_keyword(unquote(request.keyword))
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
        return {"articles": articles}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"데이터 검색 중 오류 발생: {e}")


@app.get("/")
def root():
    """기본 엔드포인트"""
    return {"message": "FastAPI 서버가 실행 중입니다."}