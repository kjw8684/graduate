import React, { useState, useEffect, useRef } from "react";

export default function SummaryCard({ title, summary, link, published, index, onView, cardRef }) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [imageError, setImageError] = useState(false);
  const [isInView, setIsInView] = useState(false);
  const observerRef = useRef(null);

  // Intersection Observer로 카드가 화면에 보이는지 감지
  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting && !isInView) {
          setIsInView(true);
          if (onView) {
            onView(index);
          }
        }
      },
      {
        threshold: 0.5 // 카드의 50%가 보일 때 트리거
      }
    );

    if (observerRef.current) {
      observer.observe(observerRef.current);
    }

    return () => {
      if (observerRef.current) {
        observer.unobserve(observerRef.current);
      }
    };
  }, [index, onView, isInView]);

  const formatDate = (dateString) => {
    if (!dateString) return "날짜 미상";
    try {
      const date = new Date(dateString);
      const now = new Date();
      
      // 오늘 00:00:00과 어제 00:00:00 기준으로 비교
      const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
      const yesterday = new Date(today);
      yesterday.setDate(yesterday.getDate() - 1);
      
      // 기사 날짜를 00:00:00 기준으로 맞춤
      const articleDate = new Date(date.getFullYear(), date.getMonth(), date.getDate());
      
      if (articleDate.getTime() === today.getTime()) {
        return "오늘";
      }
      
      if (articleDate.getTime() === yesterday.getTime()) {
        return "어제";
      }
      
      // 7일 이내
      const diffTime = today.getTime() - articleDate.getTime();
      const diffDays = Math.floor(diffTime / (1000 * 60 * 60 * 24));
      
      if (diffDays > 0 && diffDays < 7) {
        return `${diffDays}일 전`;
      }
      
      if (diffDays >= 7 && diffDays < 30) {
        return `${Math.floor(diffDays / 7)}주 전`;
      }
      
      return date.toLocaleDateString('ko-KR', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      });
    } catch (error) {
      return "날짜 미상";
    }
  };

  const formatTime = (dateString) => {
    if (!dateString) return "";
    try {
      const date = new Date(dateString);
      return date.toLocaleTimeString('ko-KR', {
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch (error) {
      return "";
    }
  };

  const truncateText = (text, maxLength = 200) => {
    if (!text) return "";
    return text.length > maxLength ? text.substring(0, maxLength) + "..." : text;
  };

  const getTimelineColor = (index) => {
    const colors = [
      "bg-blue-500", "bg-green-500", "bg-purple-500", "bg-red-500", 
      "bg-yellow-500", "bg-indigo-500", "bg-pink-500", "bg-gray-500"
    ];
    return colors[index % colors.length];
  };

  return (
    <div 
      ref={(el) => {
        observerRef.current = el;
        if (cardRef) cardRef(el);
      }}
      className="relative"
    >
      {/* 타임라인 라인 */}
      <div className="absolute left-6 top-12 bottom-0 w-0.5 bg-gray-200"></div>
      
      {/* 타임라인 도트 */}
      <div className={`absolute left-4 top-8 w-4 h-4 rounded-full ${getTimelineColor(index)} border-2 border-white shadow-md z-10 ${isInView ? 'ring-2 ring-opacity-50 ring-blue-400' : ''}`}></div>
      
      {/* 카드 콘텐츠 */}
      <div className="ml-12 mb-6">
        <div className={`bg-white rounded-lg shadow-sm hover:shadow-md transition-all duration-200 border ${isInView ? 'border-blue-200 shadow-lg' : 'border-gray-100'}`}>
          {/* 헤더 */}
          <div className="pt-8 px-4 pb-4 border-b border-gray-50">
            <div className="flex justify-between items-start gap-4">
              <h3 className="text-lg font-semibold text-gray-800 leading-tight hover:text-blue-600 transition-colors">
                {title}
              </h3>
              <div className="text-right text-sm text-gray-500 whitespace-nowrap">
                <div className="font-medium">{formatDate(published)}</div>
                <div className="text-xs">{formatTime(published)}</div>
              </div>
            </div>
          </div>

          {/* 본문 */}
          <div className="p-4">
            <div className="text-gray-700 leading-relaxed">
              {isExpanded ? (
                <div className="whitespace-pre-wrap">{summary}</div>
              ) : (
                <div>{truncateText(summary)}</div>
              )}
            </div>

            {summary && summary.length > 200 && (
              <button
                onClick={() => setIsExpanded(!isExpanded)}
                className="mt-2 text-blue-500 hover:text-blue-700 text-sm font-medium transition-colors"
              >
                {isExpanded ? "접기" : "더 보기"}
              </button>
            )}
          </div>

          {/* 푸터 */}
          <div className="px-4 pb-4 flex justify-between items-center">
            <a
              href={link}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center px-3 py-2 text-sm font-medium text-blue-600 hover:text-blue-800 hover:bg-blue-50 rounded-md transition-colors"
            >
              <svg className="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
              </svg>
              원문 보기
            </a>
            
            <div className="flex items-center space-x-2 text-xs text-gray-400">
              <span>#{index + 1}</span>
              {isInView && <span className="text-blue-500 font-medium">● 읽는 중</span>}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
