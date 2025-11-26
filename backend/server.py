"""
Smart News Project - Backend Server

개인화된 뉴스 시스템을 위한 FastAPI 백엔드 서버
- 사용자 인증 (회원가입, 로그인, 비밀번호 관리)
- 뉴스 개인화 (즐겨찾기 기반)
- 벡터 검색을 통한 유사 뉴스 추천
"""

import os
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import unquote
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from pymongo import MongoClient

# auth.py에서 인증 관련 함수들 import
from auth import (
    authenticate_user, create_user, get_user_by_email,
    create_access_token, verify_token, update_last_login,
    get_favorites, save_favorite, delete_favorite,
    update_user_summary_preference, get_user_summary_preference,
    reset_password_with_temporary, change_password,
    get_last_viewed_index, update_last_viewed_index
)

# pull_data.py에서 검색 관련 함수 import
from pull_data import search_articles_by_vector

# 환경 변수 로드
load_dotenv()

# 즐겨찾기 매핑 헬퍼 함수
def map_favorites_to_articles(user_email, articles, last_login=None):
    """기사 목록에 즐겨찾기 정보를 매핑하고 새 기사 인덱스 반환"""
    if not user_email:
        print("[map_favorites_to_articles] user_email이 None입니다. 빈 배열 반환.")
        return [], -1
    if not articles:
        print("[map_favorites_to_articles] articles가 None 또는 빈 배열입니다. 빈 배열 반환.")
        return [], -1
    try:
        favorites = list(favorites_collection.find({"user_email": user_email}))
        favorite_keywords = [fav["keyword"] for fav in favorites]
        print(f"[map_favorites_to_articles] last_login 기준: {last_login}")
        print(f"[map_favorites_to_articles] 즐겨찾기 개수: {len(favorites)}")
        new_keywords = set()
        if last_login:
            for fav in favorites:
                print(f"[map_favorites_to_articles] 즐겨찾기 {fav['keyword']} created_at: {fav.get('created_at')}")
                if fav.get("created_at") and fav["created_at"] > last_login:
                    new_keywords.add(fav["keyword"])
        print(f"[map_favorites_to_articles] new_keywords: {new_keywords}")
        
        # link 기준으로 중복 제거
        unique_articles = {}
        for article in articles:
            link = article.get('link', None)
            if link and link not in unique_articles:
                unique_articles[link] = article
        
        mapped = []
        first_new_article_index = -1
        for idx, article in enumerate(unique_articles.values()):
            matched = []
            if "matched_keyword" in article:
                if isinstance(article["matched_keyword"], list):
                    matched.extend(article["matched_keyword"])
                else:
                    matched.append(article["matched_keyword"])
            for kw in favorite_keywords:
                if kw in article.get("title", "") or kw in article.get("summary", ""):
                    if kw not in matched:
                        matched.append(kw)
            
            # 최대 3개까지만 포함
            matched_limited = matched[:3]
            is_new = any(kw in new_keywords for kw in matched_limited)
            print(f"[map_favorites_to_articles] 기사: {article.get('title', '')[:30]}... matched: {matched_limited}, is_new: {is_new}")
            
            if first_new_article_index == -1 and is_new:
                first_new_article_index = idx
            
            mapped.append({
                **article,
                "favorites": matched_limited,
                "is_new_favorite": is_new
            })
        
        return mapped, first_new_article_index
    except Exception as e:
        print(f"[map_favorites_to_articles] 예외 발생: {e}")
        return [], -1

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
            user_email = user["email"]
            previous_login = user.get("last_login")
            print(f"[로그인] 이전 로그인 시간: {previous_login}")
            now = datetime.utcnow()
            update_last_login(user_email)
            print(f"[로그인] 새로운 로그인 시간 저장: {now}")
            token = create_access_token(data={"sub": user_email})
            return {
                "access_token": token,
                "token_type": "bearer",
                "user": {
                    "email": user_email,
                    "name": user.get("name"),
                    "last_login": previous_login,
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
def get_user_favorites(original_last_login: Optional[str] = None, current_user=Depends(get_current_user)):
    """사용자 즐겨찾기 조회"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    try:
        favorites = get_favorites(current_user["email"])
        user = users_collection.find_one({"email": current_user["email"]})
        last_login = user.get("last_login") if user else None
        
        # original_last_login이 제공되면 사용, 없으면 현재 last_login 사용
        if original_last_login:
            print(f"🔍 즐겨찾기 NEW 판별 - 저장된 로그인 시간 사용: {original_last_login}")
            last_login_dt = datetime.fromisoformat(original_last_login.replace('Z', '+00:00'))
        else:
            print(f"🔍 즐겨찾기 NEW 판별 - 현재 로그인 시간 사용")
            # last_login을 datetime 객체로 변환
            last_login_dt = None
            if last_login:
                if isinstance(last_login, str):
                    try:
                        last_login_dt = datetime.fromisoformat(last_login.replace('Z', '+00:00'))
                    except:
                        last_login_dt = datetime.fromisoformat(last_login)
                else:
                    last_login_dt = last_login
        
        print(f"🔍 즐겨찾기 조회 - 사용자: {current_user['email']}, last_login: {last_login_dt}")
        
        for item in favorites:
            item["_id"] = str(item["_id"])
            keyword = item.get("keyword")
            
            # new 여부 계산: 해당 키워드로 마지막 로그인 이후 새 뉴스가 있는지 확인
            item["is_new"] = False
            
            if last_login_dt and keyword:
                try:
                    print(f"  🔍 '{keyword}' 검색 중... (after_date={last_login_dt})")
                    # 해당 키워드로 마지막 로그인 이후 기사가 있는지 검색
                    results = search_articles_by_vector(keyword, similarity_threshold=0.3, after_date=last_login_dt)
                    
                    print(f"  📊 '{keyword}' 검색 결과: {len(results) if results else 0}개")
                    if results and len(results) > 0:
                        item["is_new"] = True
                        print(f"  ✅ '{keyword}': NEW (새 뉴스 {len(results)}개)")
                    else:
                        print(f"  - '{keyword}': 새 뉴스 없음")
                except Exception as search_error:
                    import traceback
                    print(f"  ⚠️ '{keyword}' 검색 오류: {search_error}")
                    print(f"  ⚠️ 트레이스백: {traceback.format_exc()}")
                    # 검색 실패 시에는 기존 로직 사용 (created_at 비교)
                    if item.get("created_at") and item["created_at"] > last_login:
                        item["is_new"] = True
        
        return {"favorites": favorites}
    except Exception as e:
        print(f"❌ 즐겨찾기 조회 오류: {e}")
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
def get_personalized_news(request: Request, current_user=Depends(get_current_user), summary_type: int = 3):
    """사용자 맞춤 뉴스 조회 (로그인 시간 기반, 첫 번째 호출에서만 로그인 시간 업데이트)"""
    if not current_user:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")


    from datetime import datetime

    user_email = current_user['email']
    print(f"🔍 사용자: {user_email}")

    # 사용자 정보 조회
    user = users_collection.find_one({"email": user_email})
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")

    # 쿼리 파라미터로 전달된 prev_login 값 우선 사용
    prev_login = request.query_params.get('prev_login')
    if prev_login:
        try:
            last_login = datetime.fromisoformat(prev_login)
            print(f"🔍 쿼리 파라미터 prev_login 사용: {last_login}")
        except Exception as e:
            print(f"⚠️ prev_login 파싱 오류: {e}")
            last_login = user.get("last_login")
            print(f"🔍 DB last_login 사용: {last_login}")
    else:
        last_login = user.get("last_login")
        print(f"🔍 DB last_login 사용: {last_login}")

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

        # 모든 검색 결과를 추가 (중복 제거, matched_keyword 리스트 관리)
        for article in results:
            if article:
                link = article.get('link', '')
                if link:
                    existing = next((a for a in all_articles if a.get('link', '') == link), None)
                    if existing:
                        if 'matched_keyword' in existing:
                            if isinstance(existing['matched_keyword'], list):
                                if keyword not in existing['matched_keyword']:
                                    existing['matched_keyword'].append(keyword)
                            else:
                                if existing['matched_keyword'] != keyword:
                                    existing['matched_keyword'] = [existing['matched_keyword'], keyword]
                        else:
                            existing['matched_keyword'] = [keyword]
                    else:
                        article['matched_keyword'] = [keyword]
                        all_articles.append(article)
                        seen_links.add(link)
                        print(f"   - 유사도 {article.get('similarity_score', 0):.3f}: {article.get('title', 'N/A')[:50]}... 발행일: {article.get('published', 'N/A')}")

    # 발행 시간 기준으로 정렬 (최신순)
    all_articles.sort(key=lambda x: x.get('published', ''), reverse=True)

    # summary_type에 맞는 summary 필드만 필터링
    summary_field = f"summary{summary_type}" if summary_type != 1 else "summary"
    filtered_articles = [a for a in all_articles if summary_field in a and a[summary_field]]
    print(f"🔍 summary_type={summary_type}, summary_field={summary_field}, 필터링 후 {len(filtered_articles)}개 기사")

    final_articles = filtered_articles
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

    mapped_articles, first_new_article_index = map_favorites_to_articles(user_email, final_articles, last_login)
    return {
        "articles": mapped_articles,
        "last_login": last_login.isoformat() if last_login else None,
        "favorites_count": len(favorite_keywords),
        "total_found": len(mapped_articles),
        "first_new_article_index": first_new_article_index
    }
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
        results = search_articles_by_vector(decoded_keyword)
        articles = []
        first_old_article_index = -1
        user_email = current_user["email"] if current_user else None

        all_articles = []
        for i, article in enumerate(results):
            if request.summary_type == 3:
                summary = article.get("summary3")
            elif request.summary_type == 1:
                summary = article.get("summary1")
            else:
                summary = article.get("summary")
            article_data = {
                "title": article.get("title"),
                "link": article.get("link"),
                "published": article.get("published"),
                "summary": summary,
            }
            all_articles.append({**article, **article_data})

        # 프론트에서 전달받은 original_last_login(최초 접속 시점)을 기준으로 new 판별만 사용
        new_login_for_new = None
        if hasattr(request, 'original_last_login') and request.original_last_login:
            from datetime import datetime
            new_login_for_new = datetime.fromisoformat(request.original_last_login.replace('Z', '+00:00'))
            print(f"🔍 검색 API - 저장된 로그인 시간 사용: {new_login_for_new}")
        
        # 즐겨찾기 정보 매핑
        final_articles, first_new_article_index = map_favorites_to_articles(user_email, all_articles, last_login=new_login_for_new)
        
        # 기사 발행 시간 기준으로 분리선 위치 재계산 (즐겨찾기 검색일 때만)
        if new_login_for_new and len(final_articles) > 0:
            from email.utils import parsedate_to_datetime
            
            print(f"🔍 기사 발행 시간 기준으로 분리선 위치 계산")
            print(f"  - 로그인 시간: {new_login_for_new}")
            first_new_article_index = -1
            first_old_article_index = -1  # 첫 번째 오래된 기사의 인덱스
            
            for idx, article in enumerate(final_articles):
                published_str = article.get("published")
                if published_str:
                    try:
                        # published가 datetime 객체인 경우와 문자열인 경우 모두 처리
                        if isinstance(published_str, str):
                            # RFC 2822 형식 (예: 'Sat, 18 Oct 2025 17:46:18 +0900') 파싱 시도
                            try:
                                published = parsedate_to_datetime(published_str)
                            except:
                                # ISO 형식 파싱 시도
                                published = datetime.fromisoformat(published_str.replace('Z', '+00:00'))
                        else:
                            published = published_str
                        
                        # 발행 시간이 로그인 시간보다 이후면 새 기사
                        # timezone-aware 비교를 위해 둘 다 UTC로 변환
                        published_utc = published
                        login_utc = new_login_for_new
                        
                        if published.tzinfo is None:
                            # naive datetime을 UTC로 가정
                            published_utc = published.replace(tzinfo=timezone.utc)
                        
                        if new_login_for_new.tzinfo is None:
                            login_utc = new_login_for_new.replace(tzinfo=timezone.utc)
                        
                        print(f"    - 발행(UTC): {published_utc}, 로그인(UTC): {login_utc}")
                        is_new = published_utc > login_utc
                        print(f"    - 비교 결과: {published_utc} > {login_utc} = {is_new}")
                        
                        # 첫 번째 새 기사 인덱스 저장
                        if is_new and first_new_article_index == -1:
                            first_new_article_index = idx
                            print(f"    ✅ 첫 번째 새 기사 발견! index={idx}")
                        
                        # 첫 번째 오래된 기사 인덱스 저장 (분리선 위치)
                        if not is_new and first_old_article_index == -1:
                            first_old_article_index = idx
                            print(f"    🔴 첫 번째 오래된 기사 발견! index={idx} (분리선 위치)")
                    except Exception as e:
                        print(f"    ⚠️ 날짜 파싱 오류: {e}")
                        continue
            
            # first_new_article_index 결정:
            # - first_old_article_index가 있으면 그 값 사용 (새 기사와 오래된 기사의 경계)
            # - first_old_article_index가 -1이면:
            #   - first_new_article_index가 0이면: 모든 기사가 새 기사 → 0
            #   - first_new_article_index가 -1이면: 모든 기사가 오래된 기사 → -1
            if first_old_article_index != -1:
                first_new_article_index = first_old_article_index
                print(f"  ✅ 분리선 위치: index={first_old_article_index} (새 기사 {first_old_article_index}개)")
            elif first_new_article_index == 0:
                first_new_article_index = 0
                print(f"  ℹ️ 모든 기사가 새 기사 - first_new_article_index: 0")
            else:
                first_new_article_index = -1
                print(f"  ℹ️ 모든 기사가 오래된 기사 - first_new_article_index: -1")
            
            print(f"  - 최종 first_new_article_index: {first_new_article_index}")
        
        last_viewed_index = 0
        if current_user:
            last_viewed_index = get_last_viewed_index(current_user["email"], decoded_keyword)
        
        response_data = {
            "articles": final_articles,
            "last_viewed_index": last_viewed_index,
            "first_new_article_index": first_new_article_index,
            "last_login": new_login_for_new.isoformat() if new_login_for_new else None
        }
        print(f"✅ 검색 API 응답 완료: {len(final_articles)}개 기사, first_new_article_index={first_new_article_index}")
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