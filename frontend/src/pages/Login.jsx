import React, { useState } from "react";
import { useNavigate } from "react-router-dom";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const navigate = useNavigate();

  const handleLogin = () => {
  console.log("✅ 로그인 시도됨");
  if (email && password) {
    localStorage.setItem("isLoggedIn", "true");
    window.location.href = "/home"; //강제 새로고침 + 페이지 이동
  } else {
    alert("이메일과 비밀번호를 입력해주세요.");
  }
};


  return (
    <div className="flex items-center justify-center h-screen bg-gray-100">
      <div className="bg-white p-8 rounded-xl shadow-md w-full max-w-sm">
        <h1 className="text-3xl font-bold text-blue-600 mb-2 text-center">
            스마트 뉴스 프로젝트
        </h1>
        <p className="text-center text-sm text-gray-500 mb-6">
          빠르고 똑똑한 요약 서비스
        </p>

        <div className="mb-4">
          <label className="block text-sm text-gray-700 mb-1">이메일</label>
          <input
            type="email"
            placeholder="example@email.com"
            className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring focus:border-blue-300"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>

        <div className="mb-6">
          <label className="block text-sm text-gray-700 mb-1">비밀번호</label>
          <input
            type="password"
            placeholder="비밀번호"
            className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring focus:border-blue-300"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>

        <button
          onClick={handleLogin}
          className="w-full bg-blue-500 text-white py-2 rounded-lg hover:bg-blue-600 transition"
        >
          로그인
        </button>

        <div className="mt-4 text-sm text-center text-gray-500">
          <a href="#" className="hover:underline">
            회원가입
          </a>{" "}
          또는{" "}
          <a href="#" className="hover:underline">
            비밀번호 찾기
          </a>
        </div>
      </div>
    </div>
  );
}
