import React, { useState, useEffect, useRef, useCallback } from "react";
import SearchBar from "../components/SearchBar";
import SummaryCard from "../components/SummaryCard";

export default function Home() {
  const [results, setResults] = useState([]);
  const [history, setHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [summaryType, setSummaryType] = useState(0);
  const [searchType, setSearchType] = useState("text");
  const [user, setUser] = useState(null);
  const [currentKeyword, setCurrentKeyword] = useState("");
  const [lastViewedIndex, setLastViewedIndex] = useState(0);
  
  const cardRefs = useRef([]);
  const timelineContainerRef = useRef(null);

  const categories = ["정치", "스포츠", "연예", "경제", "사회", "KO"];
  const summaryOptions = [
    { value: 0, label: "기본 요약" },
    { value: 1, label: "간단 요약" },
    { value: 3, label: "상세 요약" }
  ];

  useEffect(() => {
    // 사용자 정보 로드
    const userData = localStorage.getItem("user");
    if (userData) {
      setUser(JSON.parse(userData));
    }

    // 검색 기록 로드
    loadSearchHistory();
  }, []);

  // 스크롤 위치 복원
  useEffect(() => {
    if (results.length > 0 && lastViewedIndex > 0) {
      const targetIndex = Math.min(lastViewedIndex, results.length - 1);
      scrollToCard(targetIndex);
    }
  }, [results, lastViewedIndex]);

  // 스크롤 위치를 특정 카드로 이동
  const scrollToCard = useCallback((index) => {
    if (cardRefs.current[index]) {
      cardRefs.current[index].scrollIntoView({
        behavior: 'smooth',
        block: 'start'
      });
    }
  }, []);

  // 카드가 화면에 보일 때 마지막 조회 위치 업데이트
  const updateLastViewedIndex = useCallback(async (index) => {
    if (user && currentKeyword) {
      try {
        await fetch("http://127.0.0.1:8000/user/update-viewed", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...getAuthHeaders()
          },
          body: JSON.stringify({
            keyword: currentKeyword,
            index: index
          })
        });
      } catch (error) {
        console.error("마지막 조회 위치 업데이트 오류:", error);
      }
    }
  }, [user, currentKeyword]);

  const getAuthHeaders = () => {
    const token = localStorage.getItem("access_token");
    return token ? { "Authorization": `Bearer ${token}` } : {};
  };

  const loadSearchHistory = async () => {
    try {
      const response = await fetch("http://127.0.0.1:8000/user/history", {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        }
      });

      if (response.ok) {
        const data = await response.json();
        const keywords = data.history.map(item => item.keyword);
        setHistory([...new Set(keywords)]); // 중복 제거
      }
    } catch (error) {
      console.error("검색 기록 로드 오류:", error);
    }
  };

  const handleSearch = async (keyword) => {
    setIsLoading(true);
    setCurrentKeyword(keyword);
    
    const encodedKeyword = encodeURIComponent(keyword);

    try {
      const response = await fetch(`http://127.0.0.1:8000/search`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        },
        body: JSON.stringify({ 
          keyword: encodedKeyword, 
          summary_type: summaryType,
          search_type: searchType
        }),
      });

      if (!response.ok) {
        console.error("검색 요청 실패:", response.statusText);
        throw new Error("API 요청 실패");
      }

      const data = await response.json();

      const newResult = data.articles.map((article) => ({
        title: article.title,
        summary: article.summary,
        link: article.link,
        published: article.published,
      }));

      setResults(newResult);
      setLastViewedIndex(data.last_viewed_index || 0);
      
      // 카드 참조 배열 초기화
      cardRefs.current = [];
      
      // 검색 기록 새로고침 (로그인된 사용자만)
      if (user) {
        loadSearchHistory();
      }
    } catch (error) {
      console.error("API 요청 중 오류 발생:", error);
      alert("검색 중 오류가 발생했습니다. 다시 시도해주세요.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("isLoggedIn");
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");
    window.location.href = "/";
  };

  return (
    <div className="flex h-screen bg-gray-50">
      {/* 좌측 히스토리 */}
      <aside className="w-1/6 bg-white p-4 border-r shadow-sm overflow-y-auto">
        <div className="mb-4">
          <h2 className="font-bold text-lg mb-2 text-gray-800">� 사용자</h2>
          {user && (
            <div className="text-sm text-gray-600 mb-4">
              <p className="font-medium">{user.name}</p>
              <p className="text-xs">{user.email}</p>
            </div>
          )}
        </div>
        
        <h2 className="font-bold text-lg mb-4 text-gray-800">📜 검색 기록</h2>
        <ul className="text-sm space-y-2 text-gray-700">
          {history.length === 0 && <li className="text-gray-400">검색 내역 없음</li>}
          {history.map((keyword, idx) => (
            <li
              key={idx}
              className="cursor-pointer px-2 py-1 rounded hover:bg-gray-200 transition"
              onClick={() => handleSearch(keyword)}
            >
              {keyword}
            </li>
          ))}
        </ul>
      </aside>

      {/* 우측 메인 */}
      <main className="flex-1 p-8 overflow-y-auto bg-gray-50">
        {/* 상단 컨트롤 패널 */}
        <div className="mb-6 space-y-4">
          {/* 검색 옵션 */}
          <div className="flex flex-wrap gap-4 bg-white p-4 rounded-lg shadow-sm">
            {/* 요약 정도 선택 */}
            <div className="flex items-center space-x-2">
              <label className="text-sm font-medium text-gray-700">요약 정도:</label>
              <select
                value={summaryType}
                onChange={(e) => setSummaryType(parseInt(e.target.value))}
                className="px-3 py-1 text-sm border rounded focus:outline-none focus:ring focus:border-blue-300"
              >
                {summaryOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            {/* 검색 타입 선택 */}
            <div className="flex items-center space-x-2">
              <label className="text-sm font-medium text-gray-700">검색 방식:</label>
              <select
                value={searchType}
                onChange={(e) => setSearchType(e.target.value)}
                className="px-3 py-1 text-sm border rounded focus:outline-none focus:ring focus:border-blue-300"
              >
                <option value="text">의미 기반 검색</option>
                <option value="mcp">MCP 검색</option>
              </select>
            </div>
          </div>
        </div>

        {/* 카테고리 탭 */}
        <nav className="flex flex-wrap gap-2 border-b pb-4 mb-6">
          {categories.map((cat) => (
            <button
              key={cat}
              className="text-sm px-3 py-1 rounded-full border border-gray-300 bg-gray-50 hover:bg-blue-100 transition"
              onClick={() => handleSearch(cat)}
            >
              {cat}
            </button>
          ))}
        </nav>

        {/* 제목 + 검색창 */}
        <h1 className="text-2xl font-bold mb-6 text-gray-800">
          {searchType === "mcp" ? "MCP 기반 뉴스 검색" : "의미 기반 뉴스 검색"}
        </h1>
        <SearchBar onSearch={handleSearch} searchType={searchType} />

        {/* 로딩 중 메시지 */}
        {isLoading && (
          <div className="text-center text-blue-600 font-medium mt-8 animate-pulse">
            {searchType === "mcp" ? "MCP가 평문을 이해해서 관련 뉴스를 찾는 중입니다..." : "AI가 관련 뉴스를 찾는 중입니다..."}
          </div>
        )}

        {/* 결과 없음 메시지 */}
        {!isLoading && results.length === 0 && (
          <div className="text-center text-gray-400 mt-10">
            아직 검색 결과가 없습니다. 키워드를 입력하거나 카테고리를 선택해보세요.
          </div>
        )}

        {/* 요약 카드 출력 */}
        {results.length > 0 && (
          <div className="mt-8">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-gray-800 mb-1">검색 결과</h2>
                <p className="text-sm text-gray-600">
                  총 {results.length}개의 기사를 찾았습니다.
                  {searchType === "mcp" && " (MCP 평문 이해 기반 검색)"}
                </p>
              </div>
              <div className="text-sm text-gray-500">
                시간순으로 정렬된 뉴스 타임라인
              </div>
            </div>
            
            <div className="relative">
              {results.map((res, idx) => (
                <SummaryCard 
                  key={idx} 
                  title={res.title} 
                  summary={res.summary} 
                  link={res.link} 
                  published={res.published}
                  index={idx}
                />
              ))}
              
              {/* 타임라인 끝 마커 */}
              <div className="absolute left-6 bottom-0 w-4 h-4 bg-gray-300 rounded-full border-2 border-white"></div>
            </div>
          </div>
        )}
        
        {/* 로그아웃 버튼 */}
        <button
          onClick={handleLogout}
          className="absolute top-6 right-6 text-sm text-gray-500 hover:underline"
        >
          로그아웃
        </button>
      </main>
    </div>
  );
}
