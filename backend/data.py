# RSS 피드를 통해 한국 뉴스 데이터를 MongoDB에 저장하는 스크립트

import os
import feedparser
import requests
from dotenv import load_dotenv
from bs4 import BeautifulSoup
from pymongo import MongoClient
from openai import OpenAI

# 벡터 임베딩 관련 imports
try:
    from sentence_transformers import SentenceTransformer
    import numpy as np
    VECTOR_EMBEDDING_AVAILABLE = True
    print("✅ 벡터 임베딩 모듈 로드 성공")
except ImportError as e:
    print(f"⚠️ 벡터 임베딩 모듈 로드 실패: {e}")
    VECTOR_EMBEDDING_AVAILABLE = False

#환경변수 로드
load_dotenv()

#OpenAI 클라이언트 초기화
GPT_CLIENT = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# MongoDB 연결 설정
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DATABASE_NAME = "news_db"
COLLECTION_NAME = "rss_articles"

# MongoDB 클라이언트 초기화
client = MongoClient(MONGO_URI)
db = client[DATABASE_NAME]
collection = db[COLLECTION_NAME]

# SentenceTransformer 모델 초기화 (임베딩용)
if VECTOR_EMBEDDING_AVAILABLE:
    try:
        # 진행률 표시줄 비활성화를 위해 환경변수 설정
        os.environ['TOKENIZERS_PARALLELISM'] = 'false'
        embedding_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        embedding_model.show_progress_bar = False
        print("✅ 임베딩 모델 로드 완료")
    except Exception as e:
        print(f"⚠️ 임베딩 모델 로드 실패: {e}")
        embedding_model = None
        VECTOR_EMBEDDING_AVAILABLE = False
else:
    embedding_model = None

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


def summary_articles_by_chatgpt(data):
    try:
        prompt = (
            f"다음 뉴스 기사 본문을 요약해줘. 결과는 아래와 같은 형식으로 출력해.\n"
            f"- 전체 요약:\n"
            f"- 3줄 요약:\n"
            f"- 1줄 요약:\n"
            f"본문: {data}"
        )

        response = GPT_CLIENT.chat.completions.create(
            model="gpt-3.5-turbo",
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": "너는 한국어 뉴스 기사를 요약하는 AI야. 본문 내용만 요약하고, 어떤 설명도 덧붙이지 마. 요청한 형식으로만 출력해.",
                },
                {"role": "user", "content": prompt}
            ]
        )

        result = response.choices[0].message.content.strip()

        # 요약 결과 파싱
        lines = result.split("\n")
        summary, summary3, summary1 = "", "", ""
        for line in lines:
            if line.startswith("- 전체 요약:"):
                summary = line.replace("- 전체 요약:", "").strip()
            elif line.startswith("- 3줄 요약:"):
                summary3 = line.replace("- 3줄 요약:", "").strip()
            elif line.startswith("- 1줄 요약:"):
                summary1 = line.replace("- 1줄 요약:", "").strip()

        print("요약 완료")
        return {
            "summary": summary,
            "summary3": summary3,
            "summary1": summary1,
        }

    except Exception as e:
        print(f"⚠️ 예외 발생: {e}")
        return {"summary": None, "summary3": None, "summary1": None}


def fetch_rss_feed_and_crawl(rss_url):
    """RSS 피드에서 데이터를 가져오고, 링크를 크롤링하여 저장합니다."""
    feed = feedparser.parse(rss_url)
    articles = []
    for entry in feed.entries:
        # MongoDB에 이미 저장된 기사인지 확인
        if collection.find_one({"link": entry.link}):
            print(f"이미 저장된 기사: {entry.title}")
            continue

        # RSS에서 가져온 링크를 사용해 본문 데이터를 크롤링
        full_content = fetch_full_content(entry.link)

        # 크롤링한 원본 텍스트로 요약 생성
        start_summury = summary_articles_by_chatgpt(full_content)

        # 기사 딕셔너리 생성
        article = {
            "title": entry.title,
            "link": entry.link,
            "published": entry.published if "published" in entry else None,
            "summary": start_summury["summary"] if start_summury else None,
            "summary3": start_summury["summary3"] if start_summury else None,
            "summary1": start_summury["summary1"] if start_summury else None,
        }

        # 임베딩 생성 (크롤링한 원본 텍스트 사용)
        if VECTOR_EMBEDDING_AVAILABLE and embedding_model and full_content:
            try:
                # 제목과 원본 내용을 결합해서 임베딩 생성
                text_for_embedding = f"{entry.title} {full_content}"
                embedding = embedding_model.encode([text_for_embedding], show_progress_bar=False)[0]
                # numpy array를 리스트로 변환해서 MongoDB에 저장 가능하도록
                article["embedding"] = embedding.tolist()
                print(f"✅ 임베딩 생성 완료: {entry.title[:50]}...")
            except Exception as e:
                print(f"⚠️ 임베딩 생성 실패 ({entry.title[:50]}...): {e}")
                article["embedding"] = None
        else:
            article["embedding"] = None

        articles.append(article)
    return articles

def save_to_mongodb(articles):
    """MongoDB에 데이터를 저장합니다."""
    try:
        if articles:
            if articles:
                collection.insert_many(articles)
                print(f"{len(articles)}개의 새로운 기사가 저장되었습니다.")
                print("저장된 기사 제목:")
                for article in articles:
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

def update_existing_articles_with_embeddings():
    """기존 기사들 중 임베딩이 없는 것들에 임베딩 추가"""
    if not VECTOR_EMBEDDING_AVAILABLE or not embedding_model:
        print("⚠️ 임베딩 모델이 로드되지 않았습니다.")
        return

    try:
        # 임베딩이 없는 기사들 찾기
        articles_without_embedding = list(collection.find({"embedding": {"$exists": False}}))

        if not articles_without_embedding:
            print("✅ 모든 기사에 이미 임베딩이 있습니다.")
            return

        print(f"🔄 {len(articles_without_embedding)}개 기사에 임베딩을 추가합니다...")

        updated_count = 0
        for article in articles_without_embedding:
            try:
                # 제목과 요약을 결합해서 임베딩 생성 (원본 내용이 없으므로 요약 사용)
                text_for_embedding = f"{article.get('title', '')} {article.get('summary', '')}"
                if not text_for_embedding.strip():
                    continue

                embedding = embedding_model.encode([text_for_embedding], show_progress_bar=False)[0]

                # MongoDB에 임베딩 업데이트
                collection.update_one(
                    {"_id": article["_id"]},
                    {"$set": {"embedding": embedding.tolist()}}
                )

                updated_count += 1
                if updated_count % 10 == 0:
                    print(f"✅ {updated_count}개 기사 임베딩 완료...")

            except Exception as e:
                print(f"⚠️ 기사 임베딩 실패 ({article.get('title', 'Unknown')[:50]}...): {e}")
                continue

        print(f"🎉 총 {updated_count}개 기사에 임베딩을 추가했습니다!")

    except Exception as e:
        print(f"⚠️ 임베딩 업데이트 중 오류 발생: {e}")

# 실행 코드
if __name__ == "__main__":
    import sys

    # 명령행 인수 확인
    if len(sys.argv) > 1 and sys.argv[1] == "update_embeddings":
        # 기존 기사들에 임베딩 추가
        print("🔄 기존 기사들에 임베딩을 추가합니다...")
        update_existing_articles_with_embeddings()
    else:
        # 새 RSS 피드 처리
        rss_urls = [
            "https://www.yna.co.kr/rss/news.xml",  # 연합뉴스TV
        ]

        for rss_url in rss_urls:
            print(f"Processing RSS feed: {rss_url}")
            process_rss_feed(rss_url)

        # 새 기사 수집 후 기존 기사들의 임베딩도 업데이트
        print("\n🔄 기존 기사들 중 임베딩이 없는 것들을 업데이트합니다...")
        update_existing_articles_with_embeddings()