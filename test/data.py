# RSS 피드를 통해 한국 뉴스 데이터를 MongoDB에 저장하는 스크립트

import os
import feedparser
import requests
import time
from collections import defaultdict
from datetime import datetime
from dotenv import load_dotenv
from bs4 import BeautifulSoup
from pymongo import MongoClient
from openai import OpenAI

#환경변수 로드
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

            # <script> 태그에서 JSON 데이터 추출
            script_tag = soup.find("script", id="contentJsonData")
            if script_tag:
                raw_data = script_tag.string.strip()  # 데이터 추출
                # "BODY" 키의 값만 추출
                try:
                    body_start = raw_data.find('"BODY":"') + len('"BODY":"')
                    body_end = raw_data.find('",', body_start)
                    if body_start == -1 or body_end == -1:
                        raise ValueError("BODY 데이터를 찾을 수 없습니다.")

                    # "BODY" 값 추출 및 전처리
                    body_text = raw_data[body_start:body_end]
                    body_text = (
                        body_text.replace("\\n", "\n")
                        .replace("&apos;", "'")        # HTML 엔티티 복원
                        .replace("&quot;", "\"")       # HTML 엔티티 복원
                        .replace("\\u2026", "…")       # 유니코드 문자 복원
                        .replace("\\\"", "\"")
                        .strip()
                    )
                    return body_text
                except ValueError as ve:
                    print(f"⚠️ 데이터 전처리 오류: {ve}")
            else:
                print(f"⚠️ <script id='contentJsonData'> 태그를 찾을 수 없습니다: {article_link}")
        else:
            print(f"⚠️ 요청 실패: {response.status_code}")
    except Exception as e:
        print(f"⚠️ 오류 발생: {e}")

GPT_CLIENT = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

LAST_REQUEST_TIME = 0  # 마지막 요청 시간
REQUEST_INTERVAL = 1  # 요청 간격(초 단위)

def summary_articles_by_chatgpt(data, size=-1):
    global LAST_REQUEST_TIME
    try:
        # 요청 간격 확인
        current_time = time.time()
        if current_time - LAST_REQUEST_TIME < REQUEST_INTERVAL:
            wait_time = REQUEST_INTERVAL - (current_time - LAST_REQUEST_TIME)
            print(f"요청 간격을 유지하기 위해 {wait_time:.2f}초 대기 중...")
            time.sleep(wait_time)

        # 프롬프트 생성
        prompt = (
            f"{'그냥 요약해줘' if size == -1 else f'{size}줄로 요약해줘'}. "
            f"내용: {data}"
        )

        # API 호출
        response = GPT_CLIENT.chat.completions.create(
            model="gpt-3.5-turbo",
            temperature=0,
            messages=[
                {"role": "system", "content": "너는 한국어 뉴스 기사를 요약하는 AI야. 본문에 있는 내용만 요약하고, 아무런 설명이나 의견도 덧붙이지 마. 요약된 문장만 출력해."},
                {"role": "user", "content": prompt}
            ]
        )

        # 요청 시간 업데이트
        LAST_REQUEST_TIME = time.time()

        # 결과 반환
        print(f"요약 내용: {response.choices[0].message.content}")
        return response.choices[0].message.content

    except Exception as e:
        print(f"⚠️ 예외 발생: {e}")
        return None


def fetch_rss_feed_and_crawl(rss_url):
    """RSS 피드에서 데이터를 가져오고, 링크를 크롤링하여 저장합니다."""
    feed = feedparser.parse(rss_url)
    articles = []
    for entry in feed.entries:
        # RSS에서 가져온 링크를 사용해 본문 데이터를 크롤링
        start_summury = summary_articles_by_chatgpt(fetch_full_content(entry.link))

        article = {
            "title": entry.title,
            "link": entry.link,
            "published": entry.published if "published" in entry else None,
            "summary": start_summury if start_summury else None,
            "summary3": summary_articles_by_chatgpt(start_summury, size=3) if start_summury else None,
            "summary1": summary_articles_by_chatgpt(start_summury, size=1) if start_summury else None,
        }
        articles.append(article)
    return articles

def save_to_mongodb(articles):
    """MongoDB에 데이터를 저장합니다."""
    try:
        if articles:
            new_articles = []
            for article in articles:
                # 중복 확인: 'link' 필드를 기준으로 중복 여부 확인
                if not collection.find_one({"link": article["link"]}):
                    new_articles.append(article)

            if new_articles:
                collection.insert_many(new_articles)
                print(f"{len(new_articles)}개의 새로운 기사가 저장되었습니다.")
                print("저장된 기사 제목:")
                for article in new_articles:
                    print(f"- {article['title']}")
            else:
                print("저장할 새로운 기사가 없습니다.")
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
        "https://www.yna.co.kr/rss/news.xml",  # 연합뉴스TV
        "https://rss.joins.com/joins_news_list.xml",  # 중앙일보
        "https://www.mk.co.kr/rss/", # 매일경제
        "https://www.chosun.com/arc/outboundfeed/rss/?outputType=xml",  # 조선일보
    ]

    for rss_url in rss_urls:
        print(f"Processing RSS feed: {rss_url}")
        process_rss_feed(rss_url)