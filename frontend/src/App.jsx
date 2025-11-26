import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from "react-router-dom";
import Login from "./pages/Login";
import Register from "./pages/Register";
import ForgotPassword from "./pages/ForgotPassword";
import ChangePassword from "./pages/ChangePassword";
import Home from "./pages/Home";
import { useEffect, useState } from "react";

// 인증 체크를 위한 컴포넌트
function PrivateRoute({ children }) {
  const [isChecking, setIsChecking] = useState(true);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    const loginState = localStorage.getItem("isLoggedIn") === "true";
    const token = localStorage.getItem("access_token");
    setIsLoggedIn(loginState && token);
    setIsChecking(false);
  }, []);

  if (isChecking) {
    return <div className="flex items-center justify-center h-screen">로딩중...</div>;
  }

  return isLoggedIn ? children : <Navigate to="/login" replace />;
}

// 로그인 페이지 접근 체크
function PublicRoute({ children }) {
  const [isChecking, setIsChecking] = useState(true);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    const loginState = localStorage.getItem("isLoggedIn") === "true";
    const token = localStorage.getItem("access_token");
    setIsLoggedIn(loginState && token);
    setIsChecking(false);
  }, []);

  if (isChecking) {
    return <div className="flex items-center justify-center h-screen">로딩중...</div>;
  }

  // 이미 로그인되어 있으면 홈으로 리다이렉트
  return isLoggedIn ? <Navigate to="/" replace /> : children;
}

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
        <Route path="/register" element={<Register />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/change-password" element={<PrivateRoute><ChangePassword /></PrivateRoute>} />
        <Route path="/" element={<PrivateRoute><Home /></PrivateRoute>} />
        <Route path="/home" element={<PrivateRoute><Home /></PrivateRoute>} />
      </Routes>
    </Router>
  );
}

export default App;
