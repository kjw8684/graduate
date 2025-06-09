import os
import threading
import time
from fastapi import FastAPI, HTTPException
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

@app.get("/search")
def search_articles(keyword: str, summary_type: int = 0):
    """키워드로 MongoDB에서 데이터를 검색하고 요약 정도를 선택"""
    try:
        results = search_articles_by_keyword(keyword)
        articles = []
        for article in results:
            # 사용자가 선택한 요약 정도에 따라 반환할 요약 선택
            if summary_type == 3:
                summary = article.get("summary3")
            elif summary_type == 1:
                summary = article.get("summary1")
            else:  # 기본 요약
                summary = article.get("summary")

            articles.append({
                "title": article.get("title"),
                "link": article.get("link"),
                "published": article.get("published"),
                "summary": summary,
            })
        return {"articles": articles}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"데이터 검색 중 오류 발생: {e}")

def search_articles(keyword: str):
    """키워드로 MongoDB에서 데이터를 검색"""
    try:
        results = search_articles_by_keyword(keyword)
        articles = []
        for article in results:
            articles.append({
                "title": article.get("title"),
                "link": article.get("link"),
                "published": article.get("published"),
                "summary": article.get("summary"),
            })
        return {"articles": articles}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"데이터 검색 중 오류 발생: {e}")

@app.get("/")
def root():
    """기본 엔드포인트"""
    return {"message": "FastAPI 서버가 실행 중입니다."}