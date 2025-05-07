# RSS 피드를 통해 한국 뉴스 데이터를 MongoDB에 저장하는 스크립트

import os
import feedparser
import requests
from bs4 import BeautifulSoup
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

def fetch_full_content(article_link):
    """기사 링크를 통해 전체 내용을 가져옵니다."""
    try:
        response = requests.get(article_link)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, "html.parser")

            # 뉴스 본문이 포함된 태그를 찾습니다.
            # `div` 태그의 ID 또는 클래스 이름을 기반으로 본문을 가져옵니다.
            content_div = soup.find("div", class_="detail")  # `detail` 클래스가 본문을 포함

            # 본문이 없으면 다른 선택자를 시도합니다.
            if not content_div:
                content_div = soup.find("div", id="articleBody")  # ID 기반 선택자

            # 본문이 여전히 없으면 디버깅을 위해 HTML 출력
            if content_div:
                return content_div.get_text(strip=True)
            else:
                print(f"⚠️ 본문을 찾을 수 없습니다: {article_link}")
                print("HTML 구조를 확인하세요:")
                print(soup.prettify())  # 디버깅용 HTML 출력
        else:
            print(f"⚠️ 요청 실패: 상태 코드 {response.status_code} - {article_link}")
    except Exception as e:
        print(f"⚠️ 크롤링 중 예외 발생: {e} - {article_link}")
    return None

def fetch_rss_feed_and_crawl(rss_url):
    """RSS 피드에서 데이터를 가져오고, 링크를 크롤링하여 summary에 저장합니다."""
    feed = feedparser.parse(rss_url)
    articles = []
    for entry in feed.entries:
        # RSS에서 가져온 링크를 사용해 본문 데이터를 크롤링
        full_content = fetch_full_content(entry.link)
        article = {
            "title": entry.title,
            "link": entry.link,
            "published": entry.published if "published" in entry else None,
            "summary": full_content if full_content else entry.summary if "summary" in entry else None,
        }
        articles.append(article)
    return articles

def save_to_mongodb(articles):
    """MongoDB에 데이터를 저장합니다."""
    try:
        if articles:
            collection.insert_many(articles)
            print(f"{len(articles)}개의 기사가 저장되었습니다.")
            print("저장된 기사 제목:")
            for article in articles:
                print(f"- {article['title']}")
        else:
            print("저장할 기사가 없습니다.")
    except Exception as e:
        print(f"Error saving to MongoDB: {e}")

def process_rss_feed(rss_url):
    """RSS 피드를 처리하고 MongoDB에 저장합니다."""
    articles = fetch_rss_feed_and_crawl(rss_url)
    save_to_mongodb(articles)

# 실행 코드
if __name__ == "__main__":
    # 처리할 RSS 피드 URL 목록
    rss_urls = [
        "https://www.yonhapnewstv.co.kr/browse/feed/",  # 연합뉴스TV
        "https://rss.joins.com/joins_news_list.xml",  # 중앙일보
        "https://www.mk.co.kr/rss/", # 매일경제
        "https://www.chosun.com/arc/outboundfeed/rss/?outputType=xml",  # 조선일보
    ]

    for rss_url in rss_urls:
        print(f"Processing RSS feed: {rss_url}")
        process_rss_feed(rss_url)