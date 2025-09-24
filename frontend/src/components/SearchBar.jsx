import React, { useState, useEffect } from "react";

export default function SearchBar({ onSearch, searchType, onSearchTypeChange, summaryType, onSummaryTypeChange }) {
  const [keyword, setKeyword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isMcpAvailable, setIsMcpAvailable] = useState(false);

  const summaryOptions = [
    { value: 0, label: "기본 요약" },
    { value: 1, label: "간단 요약" },
    { value: 3, label: "상세 요약" }
  ];

  // MCP 연결 상태 확인
  useEffect(() => {
    const checkMcpConnection = async () => {
      try {
        const response = await fetch('http://127.0.0.1:8000/api/check-mcp-connection', {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
          }
        });
        if (response.ok) {
          const data = await response.json();
          setIsMcpAvailable(data.available || false);
        } else {
          setIsMcpAvailable(false);
        }
      } catch (error) {
        console.error('MCP 연결 확인 실패:', error);
        setIsMcpAvailable(false);
      }
    };
    checkMcpConnection();
  }, []);

  const handleSubmit = async () => {
    if (keyword.trim() && !isLoading) {
      setIsLoading(true);
      try {
        await onSearch(keyword);
      } finally {
        setIsLoading(false);
        setKeyword("");
      }
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const getPlaceholderText = () => {
    if (searchType === "mcp") {
      return "MCP 검색: '최근 경제 뉴스 어떤 게 있어?', '코로나 상황은 어때?' 등 자연어로 질문하세요...";
    }
    return "의미 기반 검색: '코로나 경제 영향', '기후 변화 대책', '최근 정치 뉴스' 등 키워드로 검색하세요...";
  };

  const getButtonText = () => {
    if (isLoading) return "검색 중...";
    return searchType === "mcp" ? "MCP 검색" : "의미 기반 검색";
  };

  const getButtonClass = () => {
    let baseClass = "px-6 py-3 rounded-lg font-medium transition-all duration-200 min-w-[140px] ";
    
    if (isLoading || !keyword.trim()) {
      return baseClass + "bg-gray-300 text-gray-500 cursor-not-allowed";
    }
    
    if (searchType === "mcp") {
      return baseClass + "bg-blue-600 hover:bg-blue-700 text-white shadow-lg hover:shadow-xl";
    }
    
    return baseClass + "bg-purple-600 hover:bg-purple-700 text-white shadow-lg hover:shadow-xl";
  };

  return (
    <div className="relative">
      {/* 검색 옵션 통합 */}
      <div className="mb-4 bg-white p-4 rounded-lg shadow-sm border">
        <div className="flex flex-wrap items-center gap-6">
          {/* 검색 방식 선택 */}
          <div className="flex items-center space-x-2">
            <span className="text-sm font-medium text-gray-700">검색 방식:</span>
            <div className="flex space-x-2">
              <label className="flex items-center">
                <input
                  type="radio"
                  value="vector"
                  checked={searchType === "vector"}
                  onChange={(e) => onSearchTypeChange(e.target.value)}
                  className="mr-2"
                />
                <span className="text-sm">의미 기반</span>
              </label>
              <label className={`flex items-center ${!isMcpAvailable ? 'opacity-50 cursor-not-allowed' : ''}`}>
                <input
                  type="radio"
                  value="mcp"
                  checked={searchType === "mcp"}
                  onChange={(e) => onSearchTypeChange(e.target.value)}
                  disabled={!isMcpAvailable}
                  className="mr-2"
                />
                <span className="text-sm">
                  MCP {!isMcpAvailable && "(비활성)"}
                </span>
              </label>
            </div>
          </div>

          {/* 요약 정도 선택 */}
          <div className="flex items-center space-x-2">
            <label className="text-sm font-medium text-gray-700">요약 정도:</label>
            <select
              value={summaryType}
              onChange={(e) => onSummaryTypeChange(parseInt(e.target.value))}
              className="px-3 py-1 text-sm border rounded focus:outline-none focus:ring-2 focus:ring-blue-300 focus:border-transparent"
            >
              {summaryOptions.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>
      
      <div className="flex space-x-3">
        <div className="flex-1 relative">
          <textarea
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={getPlaceholderText()}
            className="w-full border-2 border-gray-200 rounded-lg px-4 py-3 pr-12 focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent resize-none transition-all duration-200"
            rows="2"
            disabled={isLoading}
          />
          
          <div className="absolute right-3 top-1/2 transform -translate-y-1/2">
            <svg 
              className={`w-5 h-5 ${isLoading ? 'animate-spin text-purple-500' : 'text-gray-400'}`} 
              fill="none" 
              stroke="currentColor" 
              viewBox="0 0 24 24"
            >
              {isLoading ? (
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              ) : (
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
              )}
            </svg>
          </div>
        </div>
        
        <button
          onClick={handleSubmit}
          disabled={isLoading || !keyword.trim()}
          className={getButtonClass()}
        >
          {getButtonText()}
        </button>
      </div>
      
      <div className="mt-2 text-xs text-gray-500 flex items-center">
        <svg className="w-3 h-3 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        Enter 키로 검색하거나 자연어로 입력하세요 (예: "최근 경제 뉴스", "코로나 영향")
      </div>
    </div>
  );
}
