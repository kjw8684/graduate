from passlib.context import CryptContext
from pymongo import MongoClient
from datetime import datetime
import os
from dotenv import load_dotenv
import jwt
from datetime import timedelta
import random
import string
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

load_dotenv()

# MongoDB 연결 설정
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DATABASE_NAME = "news_db"
USER_COLLECTION = "users"
FAVORITES_COLLECTION = "favorites"

client = MongoClient(MONGO_URI)
db = client[DATABASE_NAME]
user_collection = db[USER_COLLECTION]
favorites_collection = db[FAVORITES_COLLECTION]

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
            "last_login": None,
            "preferred_summary_type": 3  # 기본값: 상세 요약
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

        # 로그인 시간은 개인화된 뉴스 로딩 후에 별도로 업데이트됨
        return user
    except Exception as e:
        print(f"사용자 인증 오류: {e}")
        return False

def save_favorite(user_email: str, keyword: str, results_count: int, last_viewed_index: int = 0):
    """즐겨찾기 저장"""
    try:
        # 기존 동일한 키워드 즐겨찾기가 있으면 업데이트, 없으면 새로 생성
        existing_favorite = favorites_collection.find_one({
            "user_email": user_email,
            "keyword": keyword
        })

        if existing_favorite:
            # 기존 즐겨찾기 업데이트
            favorites_collection.update_one(
                {"_id": existing_favorite["_id"]},
                {
                    "$set": {
                        "results_count": results_count,
                        "last_viewed_index": last_viewed_index,
                        "last_searched": datetime.utcnow()
                    }
                }
            )
        else:
            # 새 즐겨찾기 생성
            favorite_data = {
                "user_email": user_email,
                "keyword": keyword,
                "results_count": results_count,
                "last_viewed_index": last_viewed_index,
                "created_at": datetime.utcnow(),
                "last_searched": datetime.utcnow()
            }
            favorites_collection.insert_one(favorite_data)
        return True
    except Exception as e:
        print(f"즐겨찾기 저장 오류: {e}")
        return False

def update_last_viewed_index(user_email: str, keyword: str, last_viewed_index: int):
    """마지막으로 본 기사 인덱스 업데이트"""
    try:
        favorites_collection.update_one(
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
        favorite = favorites_collection.find_one({
            "user_email": user_email,
            "keyword": keyword
        })
        if favorite:
            return favorite.get("last_viewed_index", 0)
        return 0
    except Exception as e:
        print(f"마지막 조회 인덱스 조회 오류: {e}")
        return 0

def get_favorites(user_email: str, limit: int = 20):
    """사용자 즐겨찾기 조회"""
    try:
        favorites = favorites_collection.find(
            {"user_email": user_email}
        ).sort("last_searched", -1).limit(limit)

        return list(favorites)
    except Exception as e:
        print(f"즐겨찾기 조회 오류: {e}")
        return []

def delete_favorite(user_email: str, favorite_id: str):
    """즐겨찾기 삭제"""
    try:
        from bson import ObjectId
        result = favorites_collection.delete_one({
            "_id": ObjectId(favorite_id),
            "user_email": user_email
        })
        return result.deleted_count > 0
    except Exception as e:
        print(f"즐겨찾기 삭제 오류: {e}")
        return False

def update_last_login(user_email: str):
    """마지막 로그인 시간 업데이트"""
    try:
        user_collection.update_one(
            {"email": user_email},
            {"$set": {"last_login": datetime.utcnow()}}
        )
        return True
    except Exception as e:
        print(f"마지막 로그인 시간 업데이트 오류: {e}")
        return False

def set_last_login_to_date(user_email: str, target_date: datetime):
    """마지막 로그인 시간을 특정 날짜로 설정"""
    try:
        user_collection.update_one(
            {"email": user_email},
            {"$set": {"last_login": target_date}}
        )
        return True
    except Exception as e:
        print(f"마지막 로그인 시간 설정 오류: {e}")
        return False

def update_user_summary_preference(user_email: str, summary_type: int):
    """사용자 요약 정도 설정 업데이트"""
    try:
        user_collection.update_one(
            {"email": user_email},
            {"$set": {"preferred_summary_type": summary_type}}
        )
        return True
    except Exception as e:
        print(f"요약 정도 설정 업데이트 오류: {e}")
        return False

def get_user_summary_preference(user_email: str) -> int:
    """사용자 요약 정도 설정 조회"""
    try:
        user = user_collection.find_one({"email": user_email})
        if user:
            return user.get("preferred_summary_type", 3)  # 기본값: 상세 요약
        return 3
    except Exception as e:
        print(f"요약 정도 설정 조회 오류: {e}")
        return 3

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

def generate_temporary_password(length: int = 8) -> str:
    """임시 비밀번호 생성"""
    characters = string.ascii_letters + string.digits
    return ''.join(random.choice(characters) for _ in range(length))

def send_temporary_password_email(email: str, temp_password: str) -> bool:
    """임시 비밀번호 이메일 전송 (실제 환경에서는 SMTP 설정 필요)"""
    try:
        # 실제 환경에서는 SMTP 서버 설정이 필요합니다
        # 여기서는 콘솔에 출력하는 것으로 대체
        print(f"=== 임시 비밀번호 이메일 ===")
        print(f"수신자: {email}")
        print(f"제목: [스마트 뉴스] 임시 비밀번호 안내")
        print(f"내용:")
        print(f"안녕하세요.")
        print(f"요청하신 임시 비밀번호를 안내드립니다.")
        print(f"")
        print(f"임시 비밀번호: {temp_password}")
        print(f"")
        print(f"로그인 후 반드시 비밀번호를 변경해주세요.")
        print(f"감사합니다.")
        print(f"========================")
        
        # 실제 이메일 전송이 성공했다고 가정
        return True
    except Exception as e:
        print(f"이메일 전송 오류: {e}")
        return False

def reset_password_with_temporary(email: str) -> tuple[bool, str]:
    """임시 비밀번호로 비밀번호 재설정"""
    try:
        # 사용자 존재 확인
        user = user_collection.find_one({"email": email})
        if not user:
            return False, "등록되지 않은 이메일입니다."
        
        # 임시 비밀번호 생성
        temp_password = generate_temporary_password()
        hashed_temp_password = hash_password(temp_password)
        
        # 데이터베이스에 임시 비밀번호 저장
        result = user_collection.update_one(
            {"email": email},
            {
                "$set": {
                    "password": hashed_temp_password,
                    "password_reset_date": datetime.utcnow()
                }
            }
        )
        
        if result.modified_count > 0:
            # 이메일 전송
            if send_temporary_password_email(email, temp_password):
                return True, "임시 비밀번호가 이메일로 전송되었습니다."
            else:
                return False, "임시 비밀번호 생성은 완료되었으나 이메일 전송에 실패했습니다."
        else:
            return False, "비밀번호 재설정에 실패했습니다."
            
    except Exception as e:
        print(f"비밀번호 재설정 오류: {e}")
        return False, "비밀번호 재설정 중 오류가 발생했습니다."

def change_password(email: str, current_password: str, new_password: str) -> tuple[bool, str]:
    """비밀번호 변경"""
    try:
        # 사용자 존재 확인
        user = user_collection.find_one({"email": email})
        if not user:
            return False, "사용자를 찾을 수 없습니다."
        
        # 현재 비밀번호 확인
        if not verify_password(current_password, user["password"]):
            return False, "현재 비밀번호가 올바르지 않습니다."
        
        # 새 비밀번호 해시화
        hashed_new_password = hash_password(new_password)
        
        # 데이터베이스에 새 비밀번호 저장
        result = user_collection.update_one(
            {"email": email},
            {
                "$set": {
                    "password": hashed_new_password,
                    "password_changed_date": datetime.utcnow()
                }
            }
        )
        
        if result.modified_count > 0:
            return True, "비밀번호가 성공적으로 변경되었습니다."
        else:
            return False, "비밀번호 변경에 실패했습니다."
            
    except Exception as e:
        print(f"비밀번호 변경 오류: {e}")
        return False, "비밀번호 변경 중 오류가 발생했습니다."
