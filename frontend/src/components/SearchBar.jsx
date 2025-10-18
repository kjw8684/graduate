import React, { useState } from "react";

export default function SearchBar({ onSearch, summaryType, onSummaryTypeChange, disabled = false }) {
  const [keyword, setKeyword] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const summaryOptions = [
    { value: 0, label: "기본 요약" },
    { value: 1, label: "간단 요약" },
    { value: 3, label: "상세 요약" }
  ];

  const handleSubmit = async () => {
    if (keyword.trim() && !isLoading && !disabled) {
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
    return "키워드를 입력해주세요";
  };

  const getButtonText = () => {
    if (isLoading) return "검색 중...";
    return "뉴스 검색";
  };

  const getButtonClass = () => {
    let baseClass = "px-6 py-3 rounded-lg font-medium transition-all duration-200 min-w-[140px] ";
    
    if (isLoading || !keyword.trim()) {
      return baseClass + "bg-gray-300 text-gray-500 cursor-not-allowed";
    }
    
    return baseClass + "bg-purple-600 hover:bg-purple-700 text-white shadow-lg hover:shadow-xl";
  };

  return (
    <div className="relative">
      {/* 요약 정도 선택 */}
      <div className="mb-4 bg-white p-4 rounded-lg shadow-sm border">
        <div className="flex items-center space-x-2">
          <label className="text-sm font-medium text-gray-700">요약 정도:</label>
          <select
            value={summaryType}
            onChange={(e) => onSummaryTypeChange(parseInt(e.target.value))}
            className="px-3 py-1 text-sm border rounded focus:outline-none focus:ring-2 focus:ring-purple-300 focus:border-transparent"
          >
            {summaryOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          <span className="text-xs text-gray-500 ml-2">설정이 자동 저장됩니다</span>
        </div>
      </div>
      
      <div className="flex space-x-3">
        <div className="flex-1 relative">
          <textarea
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={disabled ? "로딩 중..." : getPlaceholderText()}
            className={`w-full border-2 rounded-lg px-4 py-3 pr-12 focus:outline-none resize-none transition-all duration-200 ${
              disabled 
                ? 'border-gray-100 bg-gray-50 cursor-not-allowed text-gray-400' 
                : 'border-gray-200 focus:ring-2 focus:ring-purple-500 focus:border-transparent'
            }`}
            rows="2"
            disabled={isLoading || disabled}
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
          disabled={isLoading || !keyword.trim() || disabled}
          className={getButtonClass()}
        >
          {disabled ? "로딩 중..." : getButtonText()}
        </button>
      </div>
      
      <div className="mt-2 text-xs text-gray-500 flex items-center">
        <svg className="w-3 h-3 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        Enter 키로 검색하세요. 검색한 키워드는 자동으로 즐겨찾기에 추가됩니다.
      </div>
    </div>
  );
}
