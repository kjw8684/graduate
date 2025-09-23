import React, { useState } from "react";

export default function SearchBar({ onSearch, searchType }) {
  const [keyword, setKeyword] = useState("");
  const [isLoading, setIsLoading] = useState(false);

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
    if (searchType === "vector") {
      return "AI 검색: '코로나 경제 영향', '기후 변화 대책' 등 자연어로 검색하세요...";
    }
    return "키워드 검색: '경제', '정치', '코로나' 등 관련 키워드를 입력하세요...";
  };

  const getButtonText = () => {
    if (isLoading) return "검색 중...";
    return searchType === "vector" ? "AI 검색" : "키워드 검색";
  };

  return (
    <div className="relative">
      <div className="flex space-x-3">
        <div className="flex-1 relative">
          <textarea
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={getPlaceholderText()}
            className="w-full border-2 border-gray-200 rounded-lg px-4 py-3 pr-12 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none transition-all duration-200"
            rows="2"
            disabled={isLoading}
          />
          
          {/* 검색 아이콘 */}
          <div className="absolute right-3 top-1/2 transform -translate-y-1/2">
            <svg 
              className={`w-5 h-5 ${isLoading ? 'animate-spin text-blue-500' : 'text-gray-400'}`} 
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
          className={`px-6 py-3 rounded-lg font-medium transition-all duration-200 min-w-[120px] ${
            isLoading || !keyword.trim()
              ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
              : searchType === "vector"
              ? 'bg-purple-600 hover:bg-purple-700 text-white shadow-lg hover:shadow-xl'
              : 'bg-blue-600 hover:bg-blue-700 text-white shadow-lg hover:shadow-xl'
          }`}
        >
          {getButtonText()}
        </button>
      </div>
      
      {/* 힌트 텍스트 */}
      <div className="mt-2 text-xs text-gray-500 flex items-center">
        <svg className="w-3 h-3 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        Enter 키로 검색하거나 {searchType === "vector" ? "질문 형태로" : "키워드를"} 입력하세요
      </div>
    </div>
  );
}
