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
        # 진행률 표시줄 비활성화를 위해 환경변수 설정
        os.environ['TOKENIZERS_PARALLELISM'] = 'false'
        model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        model.show_progress_bar = False  # 진행률 표시줄 비활성화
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
        print(f"🔍 키워드 검색: '{keyword}'")
        # 본문 내용에 검색어가 포함된 데이터 검색 (최신순으로 정렬)
        results = collection.find({"summary": {"$regex": keyword, "$options": "i"}}).sort("published", -1)
        # MongoDB cursor를 리스트로 변환
        results_list = list(results)
        print(f"🔍 검색 결과: {len(results_list)}개 발견")
        return results_list

    except Exception as e:
        print(f"⚠️ 데이터 검색 중 예외 발생: {e}")
        return []

def search_articles_by_vector(query, similarity_threshold=0.3, after_date=None):
    """
    벡터 기반 의미 검색 - 특정 유사도 이상의 모든 기사 반환
    after_date가 제공되면 해당 날짜 이후의 기사들만 검색
    """
    if not VECTOR_SEARCH_AVAILABLE:
        print("⚠️ 벡터 검색 모듈이 로드되지 않았습니다. 키워드 검색을 사용합니다.")
        return search_articles_by_keyword(query)
    
    try:
        print(f"🔍 벡터 검색 시작: '{query}'")
        
        # 쿼리를 벡터로 변환 (진행률 표시줄 비활성화)
        query_embedding = model.encode([query], show_progress_bar=False)
        print(f"🔍 쿼리 임베딩 완료")
        
        # 날짜 필터링이 있는 경우 해당 조건으로 조회
        if after_date:
            from email.utils import parsedate_to_datetime
            from datetime import timezone
            
            print(f"🔍 {after_date} 이후 기사만 조회")
            # MongoDB에서 모든 기사 조회 후 날짜 필터링
            all_articles = list(collection.find())
            articles = []
            
            for article in all_articles:
                published_str = article.get('published', '')
                if published_str:
                    try:
                        published_date = parsedate_to_datetime(published_str)
                        # after_date에 timezone 정보 추가 (UTC로 가정)
                        if after_date.tzinfo is None:
                            after_date_with_tz = after_date.replace(tzinfo=timezone.utc)
                        else:
                            after_date_with_tz = after_date
                        
                        # 둘 다 UTC로 변환하여 비교
                        published_date_utc = published_date.astimezone(timezone.utc)
                        after_date_utc = after_date_with_tz.astimezone(timezone.utc)
                        
                        if published_date_utc > after_date_utc:
                            articles.append(article)
                    except:
                        # 파싱 실패 시 포함 (안전장치)
                        articles.append(article)
        else:
            # 모든 기사를 조회
            articles = list(collection.find())
            
        print(f"🔍 데이터베이스에서 {len(articles)}개 기사 조회")
        
        if not articles:
            print("⚠️ 조건에 맞는 기사가 없습니다.")
            return []
        
        # 기사들의 벡터 생성
        article_texts = []
        article_data = []
        
        for article in articles:
            # 검색에는 모든 요약을 포함 (더 나은 매칭을 위해)
            text = f"{article.get('title', '')} {article.get('summary', '')} {article.get('summary3', '')}"
            article_texts.append(text)
            article_data.append(article)
        
        # 기사들을 벡터로 변환 (진행률 표시줄 비활성화)
        article_embeddings = model.encode(article_texts, show_progress_bar=False)
        
        # 코사인 유사도 계산
        similarities = cosine_similarity(query_embedding, article_embeddings)[0]
        
        # 유사도가 높은 순으로 정렬
        similar_indices = np.argsort(similarities)[::-1]
        
        # 유사도 기준 이상의 모든 결과 반환
        results = []
        for idx in similar_indices:
            if similarities[idx] >= similarity_threshold:  # 유사도 threshold 이상인 기사만
                article = article_data[idx].copy()
                article['similarity_score'] = float(similarities[idx])
                # ObjectId를 문자열로 변환
                if '_id' in article:
                    article['_id'] = str(article['_id'])
                results.append(article)
            else:
                # 유사도가 threshold 미만이면 더 이상 확인하지 않음 (정렬되어 있으므로)
                break
        
        # 시간순으로 정렬 (최신이 위로)
        def parse_date_for_sort(article):
            published_str = article.get('published', '')
            if not published_str:
                return 0  # 날짜가 없으면 가장 오래된 것으로 처리
            try:
                from email.utils import parsedate_to_datetime
                from datetime import datetime, timezone
                
                # RFC 2822 형식으로 파싱
                parsed_date = parsedate_to_datetime(published_str)
                
                # UTC로 변환하여 timestamp 반환 (정확한 정렬을 위해)
                if parsed_date.tzinfo is None:
                    parsed_date = parsed_date.replace(tzinfo=timezone.utc)
                
                return parsed_date.timestamp()
            except Exception as e:
                print(f"⚠️ 날짜 파싱 실패: {published_str} - {e}")
                return 0  # 파싱 실패 시 가장 오래된 것으로 처리
        
        results.sort(key=parse_date_for_sort, reverse=True)
        
        print(f"✅ 벡터 검색 완료: 유사도 {similarity_threshold} 이상인 {len(results)}개 기사 발견 (시간순 정렬)")
        for i, result in enumerate(results[:3]):  # 상위 3개만 로그 출력
            print(f"   {i+1}. 유사도 {result['similarity_score']:.3f}: {result.get('title', 'N/A')[:50]}... ({result.get('published', 'N/A')})")
        return results
        
    except Exception as e:
        print(f"⚠️ 벡터 검색 중 오류 발생: {e}")
        # 벡터 검색 실패 시 키워드 검색으로 대체
        return search_articles_by_keyword(query)

def search_articles_by_real_mcp(query: str):
    """
    진짜 MCP (Model Context Protocol)를 사용한 검색
    Claude Desktop과 MCP 서버를 통해 DB에 직접 접근
    """
    try:
        print(f"🤖 진짜 MCP 검색 시작: '{query}'")
        
        # 진짜 MCP 클라이언트 import
        from real_mcp_client import search_articles_by_mcp_sync
        
        # MCP 프로토콜을 통한 검색 실행
        results = search_articles_by_mcp_sync(query)
        
        print(f"✅ 진짜 MCP 검색 완료: {len(results)}개 결과")
        return results
        
    except ImportError as e:
        print(f"⚠️ 진짜 MCP 클라이언트 로드 실패: {e}")
        # MCP 실패 시 벡터 검색으로 대체
        return search_articles_by_vector(query)
        
    except Exception as e:
        print(f"⚠️ 진짜 MCP 검색 중 예외 발생: {e}")
        # MCP 검색 실패 시 벡터 검색으로 대체
        return search_articles_by_vector(query)

if __name__ == "__main__":
    search = input("검색할 키워드를 입력하세요: ")
    result = search_articles_by_keyword(search);
    for article in result:
        print(article)
        print("===================================")