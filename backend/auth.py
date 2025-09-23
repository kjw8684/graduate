from passlib.context import CryptContext
from pymongo import MongoClient
from datetime import datetime
import os
from dotenv import load_dotenv
import jwt
from datetime import timedelta

load_dotenv()

# MongoDB 연결 설정
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DATABASE_NAME = "news_db"
USER_COLLECTION = "users"
SEARCH_HISTORY_COLLECTION = "search_history"

client = MongoClient(MONGO_URI)
db = client[DATABASE_NAME]
user_collection = db[USER_COLLECTION]
history_collection = db[SEARCH_HISTORY_COLLECTION]

# JWT 설정
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-here")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# 비밀번호 암호화 설정
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    """비밀번호 해시화"""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """비밀번호 검증"""
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict):
    """JWT 토큰 생성"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str):
    """JWT 토큰 검증"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        if email is None:
            return None
        return email
    except jwt.PyJWTError:
        return None

def create_user(email: str, password: str, name: str) -> bool:
    """새 사용자 생성"""
    try:
        # 이미 존재하는 이메일인지 확인
        if user_collection.find_one({"email": email}):
            return False

        hashed_password = hash_password(password)
        user_data = {
            "email": email,
            "password": hashed_password,
            "name": name,
            "created_at": datetime.utcnow(),
            "last_login": None
        }
        user_collection.insert_one(user_data)
        return True
    except Exception as e:
        print(f"사용자 생성 오류: {e}")
        return False

def authenticate_user(email: str, password: str):
    """사용자 인증"""
    try:
        user = user_collection.find_one({"email": email})
        if not user:
            return False

        if not verify_password(password, user["password"]):
            return False

        # 마지막 로그인 시간 업데이트
        user_collection.update_one(
            {"email": email},
            {"$set": {"last_login": datetime.utcnow()}}
        )
        return user
    except Exception as e:
        print(f"사용자 인증 오류: {e}")
        return False

def save_search_history(user_email: str, keyword: str, results_count: int, last_viewed_index: int = 0):
    """검색 기록 저장"""
    try:
        # 기존 동일한 키워드 검색 기록이 있으면 업데이트, 없으면 새로 생성
        existing_history = history_collection.find_one({
            "user_email": user_email,
            "keyword": keyword
        })

        if existing_history:
            # 기존 기록 업데이트
            history_collection.update_one(
                {"_id": existing_history["_id"]},
                {
                    "$set": {
                        "results_count": results_count,
                        "last_viewed_index": last_viewed_index,
                        "searched_at": datetime.utcnow()
                    }
                }
            )
        else:
            # 새 기록 생성
            history_data = {
                "user_email": user_email,
                "keyword": keyword,
                "results_count": results_count,
                "last_viewed_index": last_viewed_index,
                "searched_at": datetime.utcnow()
            }
            history_collection.insert_one(history_data)
        return True
    except Exception as e:
        print(f"검색 기록 저장 오류: {e}")
        return False

def update_last_viewed_index(user_email: str, keyword: str, last_viewed_index: int):
    """마지막으로 본 기사 인덱스 업데이트"""
    try:
        history_collection.update_one(
            {
                "user_email": user_email,
                "keyword": keyword
            },
            {
                "$set": {
                    "last_viewed_index": last_viewed_index,
                    "last_updated": datetime.utcnow()
                }
            }
        )
        return True
    except Exception as e:
        print(f"마지막 조회 인덱스 업데이트 오류: {e}")
        return False

def get_last_viewed_index(user_email: str, keyword: str):
    """특정 키워드에 대한 마지막으로 본 기사 인덱스 조회"""
    try:
        history = history_collection.find_one({
            "user_email": user_email,
            "keyword": keyword
        })
        if history:
            return history.get("last_viewed_index", 0)
        return 0
    except Exception as e:
        print(f"마지막 조회 인덱스 조회 오류: {e}")
        return 0

def get_search_history(user_email: str, limit: int = 20):
    """사용자 검색 기록 조회"""
    try:
        history = history_collection.find(
            {"user_email": user_email}
        ).sort("searched_at", -1).limit(limit)

        return list(history)
    except Exception as e:
        print(f"검색 기록 조회 오류: {e}")
        return []

def get_user_by_email(email: str):
    """이메일로 사용자 정보 조회"""
    try:
        user = user_collection.find_one({"email": email})
        if user:
            user["_id"] = str(user["_id"])  # ObjectId를 문자열로 변환
        return user
    except Exception as e:
        print(f"사용자 조회 오류: {e}")
        return None
