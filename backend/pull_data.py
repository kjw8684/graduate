import os
from pymongo import MongoClient
# 벡터 검색 관련 imports를 try-except로 감싸서 오류 방지
try:
    from sentence_transformers import SentenceTransformer
    import numpy as np
    from sklearn.metrics.pairwise import cosine_similarity
    VECTOR_SEARCH_AVAILABLE = True
    print("✅ 벡터 검색 모듈 로드 성공")
except ImportError as e:
    print(f"⚠️ 벡터 검색 모듈 로드 실패: {e}")
    print("텍스트 검색만 사용 가능합니다.")
    VECTOR_SEARCH_AVAILABLE = False

# MongoDB 연결 설정
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DATABASE_NAME = "news_db"
COLLECTION_NAME = "rss_articles"

# MongoDB 클라이언트 초기화
client = MongoClient(MONGO_URI)
db = client[DATABASE_NAME]
collection = db[COLLECTION_NAME]

# Sentence Transformer 모델 로드 (전역 변수로 한 번만 로드)
if VECTOR_SEARCH_AVAILABLE:
    try:
        model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        print("✅ SentenceTransformer 모델 로드 완료")
    except Exception as e:
        print(f"⚠️ SentenceTransformer 모델 로드 실패: {e}")
        model = None
        VECTOR_SEARCH_AVAILABLE = False
else:
    model = None

def search_articles_by_keyword(keyword):
    """본문 내용에 특정 단어가 포함된 데이터를 검색하고 날짜순으로 출력"""
    try:
        # 본문 내용에 검색어가 포함된 데이터 검색 (최신순으로 정렬)
        results = collection.find({"summary": {"$regex": keyword, "$options": "i"}}).sort("published", -1)
        return results

    except Exception as e:
        print(f"⚠️ 데이터 검색 중 예외 발생: {e}")
        return None

def search_articles_by_vector(query, top_k=20):
    """벡터 유사도 기반으로 기사를 검색 (의미기반 검색)"""
    try:
        if not VECTOR_SEARCH_AVAILABLE or model is None:
            print("⚠️ 벡터 검색이 사용 불가능합니다. 기본 텍스트 검색으로 대체합니다.")
            return search_articles_by_keyword(query)
        
        # 쿼리를 벡터로 변환
        query_vector = model.encode([query])
        
        # 모든 기사를 가져와서 유사도 계산
        articles = list(collection.find({}))
        
        if not articles:
            return []
        
        similarities = []
        valid_articles = []
        
        for article in articles:
            try:
                # 제목과 요약을 합친 텍스트로 벡터 생성
                text = f"{article.get('title', '')} {article.get('summary', '')}"
                if text.strip():
                    article_vector = model.encode([text])
                    similarity = cosine_similarity(query_vector, article_vector)[0][0]
                    similarities.append(similarity)
                    valid_articles.append(article)
            except Exception as e:
                print(f"기사 벡터화 오류: {e}")
                continue
        
        if not similarities:
            return []
        
        # 관련성 있는 기사들만 필터링 (적절한 유사도 기준)
        threshold = 0.4  # 0.5에서 0.4로 하향 조정 (더 많은 관련 기사 포함)
        filtered_articles = []
        
        for i, similarity in enumerate(similarities):
            if similarity > threshold:
                article = valid_articles[i]
                article['similarity_score'] = similarity  # 유사도 점수 저장 (디버깅용)
                filtered_articles.append(article)
        
        # 필터링된 기사들을 시간순으로 정렬 (최신순)
        filtered_articles.sort(key=lambda x: x.get('published', ''), reverse=True)
        
        return filtered_articles

    except Exception as e:
        print(f"⚠️ 벡터 검색 중 예외 발생: {e}")
        # 벡터 검색 실패 시 기본 텍스트 검색으로 대체
        return search_articles_by_keyword(query)

def search_articles_by_mcp(query):
    """MCP 기반으로 평문을 이해해서 기사를 검색"""
    try:
        print(f"🔍 MCP 검색 시작: '{query}' 평문을 분석 중...")
        
        # MCP 클라이언트로 평문 이해
        from mcp_client import understand_search_query
        understanding_result = understand_search_query(query)
        
        print(f"� MCP 분석 결과: {understanding_result}")
        
        # 추출된 키워드들로 검색
        search_keywords = understanding_result.get("suggested_search_terms", [])
        detected_categories = understanding_result.get("detected_categories", [])
        search_intent = understanding_result.get("search_intent", "general")
        
        all_results = []
        
        if search_keywords:
            # 추출된 키워드들로 검색
            for keyword in search_keywords:
                print(f"🔎 키워드 '{keyword}'로 검색 중...")
                keyword_results = list(search_articles_by_keyword(keyword))
                all_results.extend(keyword_results)
            
            # 카테고리별 추가 검색
            for category in detected_categories:
                print(f"📂 카테고리 '{category}'로 추가 검색 중...")
                category_results = list(search_articles_by_keyword(category))
                all_results.extend(category_results)
        else:
            # 키워드 추출 실패 시 원본 쿼리로 벡터 검색
            print("⚠️ 키워드 추출 실패, 벡터 검색으로 대체")
            all_results = list(search_articles_by_vector(query))
        
        # 중복 제거 (link 기준)
        unique_results = []
        seen_links = set()
        
        for article in all_results:
            link = article.get('link', '')
            if link and link not in seen_links:
                seen_links.add(link)
                unique_results.append(article)
        
        # 검색 의도에 따른 정렬
        if search_intent == "recent":
            # 최신순 강화
            unique_results.sort(key=lambda x: x.get('published', ''), reverse=True)
        elif search_intent == "detailed":
            # 긴 요약 우선 (상세 정보)
            unique_results.sort(key=lambda x: len(x.get('summary', '')), reverse=True)
        else:
            # 기본: 시간순 정렬
            unique_results.sort(key=lambda x: x.get('published', ''), reverse=True)
        
        print(f"✅ MCP 검색 완료: {len(unique_results)}개 고유 기사 발견")
        return unique_results
        
    except Exception as e:
        print(f"⚠️ MCP 검색 중 예외 발생: {e}")
        # MCP 검색 실패 시 벡터 검색으로 대체
        return search_articles_by_vector(query)

if __name__ == "__main__":
    search = input("검색할 키워드를 입력하세요: ")
    result = search_articles_by_keyword(search);
    for article in result:
        print(article)
        print("===================================")