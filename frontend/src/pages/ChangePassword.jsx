import React, { useState } from "react";
import { useNavigate } from "react-router-dom";

export default function ChangePassword() {
  const [passwords, setPasswords] = useState({
    currentPassword: "",
    newPassword: "",
    confirmPassword: ""
  });
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();

  const getAuthHeaders = () => {
    const token = localStorage.getItem("access_token");
    return token ? { "Authorization": `Bearer ${token}` } : {};
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setPasswords(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    
    if (!passwords.currentPassword || !passwords.newPassword || !passwords.confirmPassword) {
      setError("모든 필드를 입력해주세요.");
      return;
    }

    if (passwords.newPassword !== passwords.confirmPassword) {
      setError("새 비밀번호가 일치하지 않습니다.");
      return;
    }

    if (passwords.newPassword.length < 6) {
      setError("새 비밀번호는 최소 6자 이상이어야 합니다.");
      return;
    }

    setIsLoading(true);

    try {
      const response = await fetch("http://127.0.0.1:8000/user/change-password", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        },
        body: JSON.stringify({
          current_password: passwords.currentPassword,
          new_password: passwords.newPassword
        }),
      });

      const data = await response.json();

      if (response.ok) {
        setSuccess("비밀번호가 성공적으로 변경되었습니다.");
        setPasswords({
          currentPassword: "",
          newPassword: "",
          confirmPassword: ""
        });
        
        // 3초 후 홈페이지로 이동
        setTimeout(() => {
          navigate("/home");
        }, 3000);
      } else {
        setError(data.detail || "비밀번호 변경에 실패했습니다.");
      }
    } catch (error) {
      console.error("비밀번호 변경 오류:", error);
      setError("서버와의 연결에 문제가 발생했습니다.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-gray-100">
      <div className="bg-white p-8 rounded-xl shadow-md w-full max-w-md">
        <h1 className="text-3xl font-bold text-blue-600 mb-2 text-center">
          비밀번호 변경
        </h1>
        <p className="text-center text-sm text-gray-500 mb-6">
          보안을 위해 새로운 비밀번호로 변경해주세요
        </p>

        {error && (
          <div className="mb-4 p-3 bg-red-100 border border-red-300 text-red-700 rounded">
            {error}
          </div>
        )}

        {success && (
          <div className="mb-4 p-3 bg-green-100 border border-green-300 text-green-700 rounded">
            {success}
            <br />
            <small>3초 후 홈페이지로 이동합니다...</small>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm text-gray-700 mb-1">현재 비밀번호</label>
            <input
              type="password"
              name="currentPassword"
              placeholder="현재 비밀번호"
              className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring focus:border-blue-300"
              value={passwords.currentPassword}
              onChange={handleInputChange}
              required
            />
          </div>

          <div>
            <label className="block text-sm text-gray-700 mb-1">새 비밀번호</label>
            <input
              type="password"
              name="newPassword"
              placeholder="새 비밀번호 (최소 6자)"
              className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring focus:border-blue-300"
              value={passwords.newPassword}
              onChange={handleInputChange}
              required
            />
          </div>

          <div>
            <label className="block text-sm text-gray-700 mb-1">새 비밀번호 확인</label>
            <input
              type="password"
              name="confirmPassword"
              placeholder="새 비밀번호 확인"
              className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring focus:border-blue-300"
              value={passwords.confirmPassword}
              onChange={handleInputChange}
              required
            />
          </div>

          <button
            type="submit"
            disabled={isLoading || success}
            className="w-full bg-blue-500 text-white py-2 rounded-lg hover:bg-blue-600 transition disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading ? "변경 중..." : "비밀번호 변경"}
          </button>
        </form>

        <div className="mt-4 text-sm text-center text-gray-500">
          <button
            onClick={() => navigate("/home")}
            className="text-blue-500 hover:underline"
          >
            홈으로 돌아가기
          </button>
        </div>
      </div>
    </div>
  );
}
