import os
from pymongo import MongoClient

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
        results = collection.find({"content": {"$regex": keyword, "$options": "i"}})
        return results

    except Exception as e:
        print(f"⚠️ 데이터 검색 중 예외 발생: {e}")
        return None

if __name__ == "__main__":
    search = input("검색할 키워드를 입력하세요: ")
    result = search_articles_by_keyword(search);
    for article in result:
        print(article)
        print("===================================")