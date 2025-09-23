#!/bin/bash

# 스마트 뉴스 프로젝트 설정 스크립트

echo "🚀 스마트 뉴스 프로젝트 설정을 시작합니다..."

# 환경 변수 파일 생성
if [ ! -f .env ]; then
    echo "📁 환경 변수 파일을 생성합니다..."
    cp .env.example .env
    echo "✅ .env 파일이 생성되었습니다. 필요한 값을 편집해주세요."
else
    echo "✅ .env 파일이 이미 존재합니다."
fi

# Python 패키지 설치
echo "📦 Python 패키지를 설치합니다..."
pip install -r requirements.txt

# 프론트엔드 패키지 설치
echo "📦 프론트엔드 패키지를 설치합니다..."
cd frontend
npm install
cd ..

echo "✅ 설정이 완료되었습니다!"
echo ""
echo "🔧 다음 단계:"
echo "1. .env 파일을 편집하여 필요한 환경 변수를 설정하세요"
echo "2. MongoDB를 실행하세요 (mongod)"
echo "3. 백엔드 서버를 실행하세요 (cd backend && python -m uvicorn server:app --reload)"
echo "4. 프론트엔드를 실행하세요 (cd frontend && npm run dev)"
