"""
Smart News Project - Backend Server

개인화된 뉴스 시스템을 위한 FastAPI 백엔드 서버
- 사용자 인증 (회원가입, 로그인, 비밀번호 관리)
- 뉴스 개인화 (즐겨찾기 기반)
- 벡터 검색을 통한 유사 뉴스 추천
- 1시간마다 자동 뉴스 수집
"""

import os
from urllib.parse import unquote
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from pymongo import MongoClient
from dotenv import load_dotenv
from pull_data import search_articles_by_vector
from auth import (
    create_user, authenticate_user, create_access_token, verify_token,
    save_favorite, get_favorites, delete_favorite, get_user_by_email,
    update_last_viewed_index, get_last_viewed_index, update_last_login,
    update_user_summary_preference, get_user_summary_preference,
    reset_password_with_temporary, change_password, set_last_login_to_date
)
from typing import Optional

# 환경 변수 로드
load_dotenv()

# MongoDB 연결 설정
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DATABASE_NAME = "news_db"
COLLECTION_NAME = "rss_articles"

# MongoDB 클라이언트 및 컬렉션 초기화
client = MongoClient(MONGO_URI)
db = client[DATABASE_NAME]
collection = db[COLLECTION_NAME]
users_collection = db["users"]
favorites_collection = db["favorites"]

# FastAPI 앱 초기화
app = FastAPI(
    title="Smart News API",
    description="개인화된 뉴스 추천 시스템",
    version="1.0.0"
)

# HTTP Bearer 인증
security = HTTPBearer()

# 세션별 로그인 시간 업데이트 추적
login_time_updated_sessions = set()

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 개발 환경용 - 운영환경에서는 특정 도메인만 허용
    allow_credentials=True,
    allow_methods=["*"],  # 모든 HTTP 메서드 허용
    allow_headers=["*"],  # 모든 헤더 허용
)

# Pydantic 모델들
class SearchRequest(BaseModel):
    keyword: str
    summary_type: int = 3  # 기본값: 3줄 요약
    original_last_login: str = None  # 즐겨찾기에서 전달받은 원본 로그인 시간 (선택적)

class SummaryPreferenceRequest(BaseModel):
    summary_type: int

class UserRegister(BaseModel):
    email: str
    password: str
    name: str

class UserLogin(BaseModel):
    email: str
    password: str

class ForgotPasswordRequest(BaseModel):
    email: str

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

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
            # 새 로그인 시 세션 리셋
            user_email = user["email"]
            if user_email in login_time_updated_sessions:
                login_time_updated_sessions.remove(user_email)
                print(f"🔄 기존 세션 리셋: {user_email}")

            token = create_access_token(data={"sub": user["email"]})
            return {
                "access_token": token,
                "token_type": "bearer",
                "user": {
                    "email": user["email"],
                    "name": user["name"],
                    "last_login": user.get("last_login"),
                    "preferred_summary_type": user.get("preferred_summary_type", 3)
                }
            }
        else:
            raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"로그인 중 오류 발생: {e}")

@app.post("/forgot-password")
def forgot_password(request: ForgotPasswordRequest):
    """비밀번호 찾기 - 임시 비밀번호 생성 및 이메일 전송"""
    try:
        success, message = reset_password_with_temporary(request.email)

        if success:
            return {"message": message}
        else:
            raise HTTPException(status_code=400, detail=message)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"비밀번호 재설정 중 오류 발생: {e}")

@app.post("/user/change-password")
def change_user_password(request: ChangePasswordRequest, current_user=Depends(get_current_user)):
    """사용자 비밀번호 변경"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        success, message = change_password(
            current_user["email"],
            request.current_password,
            request.new_password
        )

        if success:
            return {"message": message}
        else:
            raise HTTPException(status_code=400, detail=message)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"비밀번호 변경 중 오류 발생: {e}")

@app.get("/user/favorites")
def get_user_favorites(current_user=Depends(get_current_user)):
    """사용자 즐겨찾기 조회"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        favorites = get_favorites(current_user["email"])
        # MongoDB ObjectId를 문자열로 변환
        for item in favorites:
            item["_id"] = str(item["_id"])
        return {"favorites": favorites}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"즐겨찾기 조회 중 오류 발생: {e}")

class AddFavoriteRequest(BaseModel):
    keyword: str
    results_count: int = 0
    last_viewed_index: int = 0

@app.post("/user/favorites")
def add_user_favorite(request: AddFavoriteRequest, current_user=Depends(get_current_user)):
    """즐겨찾기 수동 추가"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        # 이미 존재하는 즐겨찾기인지 확인
        existing_favorites = get_favorites(current_user["email"])
        for fav in existing_favorites:
            if fav["keyword"].lower() == request.keyword.lower():
                return {"message": f"'{request.keyword}'는 이미 즐겨찾기에 있습니다.", "already_exists": True}

        # 새 즐겨찾기 추가
        success = save_favorite(
            current_user["email"],
            request.keyword,
            request.results_count,
            request.last_viewed_index
        )

        if success:
            return {"message": f"'{request.keyword}'가 즐겨찾기에 추가되었습니다.", "already_exists": False}
        else:
            raise HTTPException(status_code=500, detail="즐겨찾기 추가에 실패했습니다.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"즐겨찾기 추가 중 오류 발생: {e}")

@app.delete("/user/favorites/{favorite_id}")
def delete_user_favorite(favorite_id: str, current_user=Depends(get_current_user)):
    """즐겨찾기 삭제"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        success = delete_favorite(current_user["email"], favorite_id)
        if success:
            return {"message": "즐겨찾기가 삭제되었습니다."}
        else:
            raise HTTPException(status_code=404, detail="즐겨찾기를 찾을 수 없습니다.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"즐겨찾기 삭제 중 오류 발생: {e}")

@app.post("/user/summary-preference")
def update_summary_preference(request: SummaryPreferenceRequest, current_user=Depends(get_current_user)):
    """사용자 요약 정도 설정 업데이트"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        success = update_user_summary_preference(current_user["email"], request.summary_type)
        if success:
            return {"message": "요약 정도 설정이 저장되었습니다.", "summary_type": request.summary_type}
        else:
            raise HTTPException(status_code=500, detail="설정 저장에 실패했습니다.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 업데이트 중 오류 발생: {e}")

@app.get("/user/summary-preference")
def get_summary_preference(current_user=Depends(get_current_user)):
    """사용자 요약 정도 설정 조회"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        summary_type = get_user_summary_preference(current_user["email"])
        return {"summary_type": summary_type}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 조회 중 오류 발생: {e}")

@app.get("/user/get-login-time")
def get_login_time(current_user=Depends(get_current_user)):
    """사용자 현재 로그인 시간 조회"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        last_login = current_user.get("last_login")
        return {
            "last_login": last_login.isoformat() if last_login else None
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"로그인 시간 조회 중 오류 발생: {e}")

@app.get("/user/personalized-news")
def get_personalized_news(current_user=Depends(get_current_user)):
    """사용자 맞춤 뉴스 조회 (로그인 시간 기반, 첫 번째 호출에서만 로그인 시간 업데이트)"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        from datetime import datetime

        user_email = current_user['email']
        print(f"🔍 사용자: {user_email}")

        # 사용자 정보 조회
        user = users_collection.find_one({"email": user_email})
        if not user:
            raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")

        last_login = user.get("last_login")
        print(f"🔍 사용자: {user_email}, 마지막 로그인: {last_login}")

        # 즐겨찾기 키워드 조회
        favorites = list(favorites_collection.find({"user_email": user_email}))
        if not favorites:
            return {"articles": [], "message": "즐겨찾기를 추가하여 맞춤 뉴스를 받아보세요!"}

        favorite_keywords = [fav["keyword"] for fav in favorites]
        print(f"🔍 즐겨찾기 키워드: {favorite_keywords}")

        if not favorite_keywords:
            return {"articles": [], "message": "즐겨찾기를 추가하여 맞춤 뉴스를 받아보세요!"}

        # 모든 즐겨찾기 키워드에서 유사도 기준 이상의 뉴스 수집
        all_articles = []
        seen_links = set()  # 중복 제거용

        for keyword in favorite_keywords:
            # 벡터 기반 검색 (마지막 로그인 이후 기사만, 유사도 0.3 이상)
            if last_login:
                results = search_articles_by_vector(keyword, similarity_threshold=0.3, after_date=last_login)
            else:
                # 첫 로그인인 경우 모든 기사에서 검색
                results = search_articles_by_vector(keyword, similarity_threshold=0.3)

            if results is None:
                results = []
            print(f"🔍 키워드 '{keyword}'로 벡터 검색된 결과: {len(results)}개")

            # 모든 검색 결과를 추가 (중복 제거)
            for article in results:
                if article:  # article이 None이 아닌지 확인
                    link = article.get('link', '')
                    if link and link not in seen_links:  # 중복되지 않은 기사만 추가
                        article['matched_keyword'] = keyword
                        all_articles.append(article)
                        seen_links.add(link)
                        print(f"   - 유사도 {article.get('similarity_score', 0):.3f}: {article.get('title', 'N/A')[:50]}... 발행일: {article.get('published', 'N/A')}")

        # 발행 시간 기준으로 정렬 (최신순)
        all_articles.sort(key=lambda x: x.get('published', ''), reverse=True)

        final_articles = all_articles
        print(f"🔍 최종 반환: {len(final_articles)}개 기사 (중복 제거 완료)")

        # 세션별 로그인 시간 업데이트 (한 번만, 기사가 있을 때만)
        if user_email not in login_time_updated_sessions and final_articles:
            print(f"🔄 [세션 {len(login_time_updated_sessions)}] 첫 번째 개인화 뉴스 로딩 - 로그인 시간 업데이트: {user_email}")
            try:
                login_time_updated_sessions.add(user_email)
                update_last_login(user_email)
                print(f"✅ [세션 {len(login_time_updated_sessions)}] 로그인 시간 업데이트 완료: {user_email}")
            except Exception as update_error:
                login_time_updated_sessions.discard(user_email)
                print(f"⚠️ 로그인 시간 업데이트 실패: {update_error}")
        elif user_email in login_time_updated_sessions:
            print(f"🔄 [세션] 이미 업데이트된 사용자 - 로그인 시간 유지: {user_email}")
        else:
            print(f"🔄 [세션] 기사가 없어서 로그인 시간 업데이트 안함: {user_email} (기사: {len(final_articles)}개)")

        return {
            "articles": final_articles,  # 유사도 기준으로 필터링된 모든 기사
            "last_login": last_login.isoformat() if last_login else None,
            "favorites_count": len(favorite_keywords),
            "total_found": len(final_articles)
        }

    except Exception as e:
        print(f"❌ 개인화 뉴스 조회 오류: {str(e)}")
        raise HTTPException(status_code=500, detail=f"맞춤 뉴스 조회 중 오류 발생: {e}")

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
    """키워드로 MongoDB에서 데이터를 검색 (벡터 검색만 사용)"""
    try:
        decoded_keyword = unquote(request.keyword)

        # 벡터 검색만 사용 (전체 기사에서 검색)
        results = search_articles_by_vector(decoded_keyword)

        articles = []
        first_old_article_index = -1  # 첫 번째 이전 기사의 인덱스 (구분선이 들어갈 위치)

        # 사용자의 마지막 로그인 시간 가져오기
        # 즐겨찾기 클릭 시 original_last_login 사용, 그렇지 않으면 현재 last_login 사용
        last_login = None
        if current_user:
            try:
                if hasattr(request, 'original_last_login') and request.original_last_login:
                    # 즐겨찾기 클릭 시 원본 로그인 시간 사용
                    from datetime import datetime
                    last_login = datetime.fromisoformat(request.original_last_login.replace('Z', '+00:00'))
                    print(f"🕐 원본 로그인 시간 사용: {last_login}")
                else:
                    last_login = current_user.get("last_login")
                    print(f"🕐 현재 로그인 시간 사용: {last_login}")
            except Exception as login_time_error:
                print(f"⚠️ 로그인 시간 처리 오류: {login_time_error}")
                last_login = current_user.get("last_login")

        for i, article in enumerate(results):
            if request.summary_type == 3:
                summary = article.get("summary3")
            elif request.summary_type == 1:
                summary = article.get("summary1")
            else:  # 기본 요약
                summary = article.get("summary")

            # 결과를 리스트에 추가
            article_data = {
                "title": article.get("title"),
                "link": article.get("link"),
                "published": article.get("published"),
                "summary": summary,
            }
            articles.append(article_data)

            # 첫 번째 이전 기사(로그인 이전) 찾기 - 여기에 구분선이 들어감
            if last_login and first_old_article_index == -1:
                published_str = article.get('published', '')
                if published_str:
                    try:
                        from email.utils import parsedate_to_datetime
                        from datetime import timezone

                        published_date = parsedate_to_datetime(published_str)

                        # last_login에 timezone 정보 추가 (UTC로 가정)
                        if last_login.tzinfo is None:
                            last_login_with_tz = last_login.replace(tzinfo=timezone.utc)
                        else:
                            last_login_with_tz = last_login

                        # 둘 다 UTC로 변환하여 비교
                        published_date_utc = published_date.astimezone(timezone.utc)
                        last_login_utc = last_login_with_tz.astimezone(timezone.utc)

                        # 이전 기사(로그인 이전)인 경우
                        if published_date_utc <= last_login_utc:
                            first_old_article_index = i
                    except:
                        pass  # 파싱 실패 시 무시

        # 마지막으로 본 위치 조회 (즐겨찾기에 있는 경우에만)
        last_viewed_index = 0
        if current_user:
            last_viewed_index = get_last_viewed_index(current_user["email"], decoded_keyword)

        # 응답 데이터 안전하게 생성
        response_data = {
            "articles": articles,
            "last_viewed_index": last_viewed_index,
            "first_new_article_index": first_old_article_index,  # 구분선이 들어갈 위치
        }

        # last_login을 안전하게 변환
        try:
            if last_login:
                response_data["last_login"] = last_login.isoformat()
            else:
                response_data["last_login"] = None
        except Exception as date_error:
            print(f"⚠️ last_login 변환 오류: {date_error}")
            response_data["last_login"] = None

        print(f"✅ 검색 API 응답 완료: {len(articles)}개 기사")
        return response_data

    except Exception as e:
        import traceback
        print(f"❌ 검색 API 오류: {e}")
        print(f"❌ 트레이스백: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"데이터 검색 중 오류 발생: {str(e)}")


@app.get("/test/db-status")
def check_db_status():
    """데이터베이스 상태 확인"""
    try:
        # 전체 기사 수 확인
        total_count = db[COLLECTION_NAME].count_documents({})

        # 최근 기사 5개 가져오기
        recent_articles = list(db[COLLECTION_NAME].find({}).sort("published", -1).limit(5))

        # 트럼프 관련 기사 수 확인
        trump_count = db[COLLECTION_NAME].count_documents({"summary": {"$regex": "트럼프", "$options": "i"}})

        return {
            "total_articles": total_count,
            "trump_articles": trump_count,
            "recent_articles": [
                {
                    "title": article.get("title", "N/A")[:100],
                    "published": article.get("published", "N/A"),
                    "summary": article.get("summary", "N/A")[:200]
                } for article in recent_articles
            ]
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/")
def root():
    """기본 엔드포인트"""
    return {"message": "FastAPI 서버가 실행 중입니다."}

# # 1시간마다 뉴스 데이터를 가져오는 백그라운드 함수
# # ================================
# # 자동 뉴스 수집 (1시간마다)
# # ================================
# #
# # 1시간마다 자동으로 뉴스를 수집하려면 다음 코드의 주석을 해제하세요:
# #
# import threading
# import time
# from data import process_rss_feed

# def periodic_data_fetch(interval=3600):
#     """주기적으로 RSS 데이터를 가져와 MongoDB에 저장"""
#     while True:
#         print("RSS 데이터를 가져오는 중...")
#         rss_urls = [
#             "https://www.yna.co.kr/rss/news.xml",  # 연합뉴스TV
#         ]
#         for rss_url in rss_urls:
#             process_rss_feed(rss_url)
#         print("RSS 데이터 저장 완료.")
#         time.sleep(interval)


# #
# # 백그라운드 스케줄러 시작 (주석 해제 시)
# thread = threading.Thread(target=periodic_data_fetch, args=(3600,), daemon=True)
# thread.start()


if __name__ == "__main__":
    import uvicorn

    print("🚀 Smart News API 서버를 시작합니다...")
    print("� API 문서: http://localhost:8000/docs")
    print("💡 자동 뉴스 수집을 원하면 상단 주석을 참고하세요.")

    # 서버 시작
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)