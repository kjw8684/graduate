import os
import http.client
import json
import requests
import pull_data
from dotenv import load_dotenv
from collections import defaultdict
from datetime import datetime

#환경변수 로드
load_dotenv()

# Naver API 설정
HOST = "clovastudio.stream.ntruss.com"  # 올바른 호스트 이름
API_KEY = os.getenv("NAVER_API_KEY")  # 환경 변수에서 API 키 가져오기
REQUEST_ID = "unique-request-id"  # 요청 ID (임의로 설정 가능)

class CompletionExecutor:
    def __init__(self, host, api_key, request_id):
        self._host = host
        self._api_key = api_key
        self._request_id = request_id

    def _send_request(self, completion_request):
        headers = {
            'Content-Type': 'application/json; charset=utf-8',
            'Authorization': f"Bearer {self._api_key}",
            'X-NCP-CLOVASTUDIO-REQUEST-ID': self._request_id
        }
        try:
            conn = http.client.HTTPSConnection(self._host)
            # 요청 경로 수정
            conn.request('POST', '/testapp/v1/api-tools/summarization/v2', json.dumps(completion_request), headers)
            response = conn.getresponse()
            if response.status != 200:
                print(f"⚠️ API 호출 실패: {response.status}, {response.reason}")
                return None
            result = json.loads(response.read().decode(encoding='utf-8'))
            conn.close()
            return result
        except Exception as e:
            print(f"⚠️ 예외 발생: {e}")
            return None

    def execute(self, completion_request):
        return self._send_request(completion_request)

def summary_articles_by_naverapi(data):
    """MongoDB에서 가져온 데이터를 Naver API를 통해 날짜별로 요약"""
    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        }

        # 날짜별로 데이터를 그룹화
        articles_by_date = defaultdict(list)
        for article in data:
            date_str = article.get("published", "")  # 날짜 필드 가져오기
            print(f"날짜 문자열: {date_str}")
            if date_str:
                try:
                    # 날짜 문자열을 datetime 객체로 변환
                    date_obj = datetime.strptime(date_str, "%a, %d %b %Y %H:%M:%S %z")
                    articles_by_date[date_obj.date()].append(article)
                except ValueError:
                    print(f"⚠️ 잘못된 날짜 형식: {date_str}")
                    continue

        # 날짜별로 요약 요청
        for date, articles in sorted(articles_by_date.items()):
            print(f"📅 {date} 날짜의 뉴스 요약 시작...")
            texts_to_summarize = [article.get("content", "") for article in articles]

            payload = {
                "texts": texts_to_summarize,  # 요약할 텍스트 리스트
                "autoSentenceSplitter": True,
                "segCount": -1,
                "segMaxSize": 1000,
                "segMinSize": 300,
                "includeAiFilters": False,
            }

            # Naver API 호출
            executor = CompletionExecutor(HOST, API_KEY, REQUEST_ID)
            response = executor.execute(payload)
            if response and "result" in response and "text" in response["result"]:
                print("요약 결과:")
                print(response["result"]["text"])
            else:
                print("요약 실패:")
                print(response)

    except Exception as e:
        print(f"⚠️ 요약 중 오류 발생: {e}")

# 함수 호출 예시
if __name__ == "__main__":
    summary_articles_by_naverapi(pull_data.search_articles_by_keyword("韓"));