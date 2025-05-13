import os
from pymongo import MongoClient
from dotenv import load_dotenv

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

def search_articles_by_keyword(keyword):
    """본문 내용에 특정 단어가 포함된 데이터를 검색하고 날짜순으로 출력"""
    try:
        # 본문 내용에 검색어가 포함된 데이터 검색
        results = collection.find({"summary": {"$regex": keyword, "$options": "i"}})

        # 결과 출력
        for article in results:
            print(f"날짜: {article.get('published')}")
            print(f"본문: {article.get('summary')}")
            print("-" * 50)
    except Exception as e:
        print(f"⚠️ 데이터 검색 중 예외 발생: {e}")

# 함수 호출 예시
if __name__ == "__main__":
    search_keyword = input("검색할 단어를 입력하세요: ")
    search_articles_by_keyword(search_keyword)