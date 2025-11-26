import React, { useState, useEffect, useRef } from "react";

export default function SummaryCard({ title, summary, link, published, index, onView, cardRef, favorites = [], isNewFavorite = false, onFavoriteClick, showFavoriteBadges = false }) {
  // 즐겨찾기 뱃지 최대 3개, 초과 시 ... 표시 (맞춤 뉴스일 때만)
  const showFavorites = showFavoriteBadges && Array.isArray(favorites) ? favorites.slice(0, 3) : [];
  const hasMore = showFavoriteBadges && Array.isArray(favorites) ? favorites.length > 3 : false;

  // new/노란색 배경 표시 상태 관리
  const [removedNew, setRemovedNew] = useState(false);
  const showNew = showFavoriteBadges && isNewFavorite && !removedNew;

  // 타임라인 도트 색상 함수 (예시)
  function getTimelineColor(idx) {
    const colors = ["bg-blue-400", "bg-green-400", "bg-yellow-400", "bg-pink-400", "bg-purple-400"];
    return colors[idx % colors.length];
  }

  // 날짜 포맷 함수 (예시)
  function formatDate(dateStr) {
    if (!dateStr) return "";
    const d = new Date(dateStr);
    return d.toLocaleDateString();
  }
  function formatTime(dateStr) {
    if (!dateStr) return "";
    const d = new Date(dateStr);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  // 요약 텍스트 자르기 (예시)
  function truncateText(text, len = 200) {
    if (!text) return "";
    return text.length > len ? text.slice(0, len) + "..." : text;
  }

  // observerRef 정의
  const observerRef = useRef(null);
  const [isExpanded, setIsExpanded] = useState(false);
  const [imageError, setImageError] = useState(false);
  const [isInView, setIsInView] = useState(false);
  const [showTooltip, setShowTooltip] = useState(false);
  return (
    <div
      ref={(el) => {
        observerRef.current = el;
        if (cardRef) cardRef(el);
      }}
      className={`relative`}
    >
      {/* 즐겨찾기 키워드 뱃지 (맞춤 뉴스일 때만 표시) */}
      {showFavoriteBadges && showFavorites.length > 0 && (
        <div className="absolute left-2 top-2 flex items-center space-x-1 z-20">
          {showFavorites.map((fav, idx) => (
            <span
              key={fav}
              className={`px-2 py-1 rounded text-xs ${showNew ? 'bg-yellow-200 text-yellow-900 font-bold' : 'bg-blue-100 text-blue-700'} cursor-pointer`}
              onClick={() => setRemovedNew(true)}
              title={showNew ? '새로운 즐겨찾기' : ''}
              style={{ userSelect: 'none', cursor: 'pointer' }}
            >
              {fav}
              {showNew && <span className="ml-1 text-xs font-bold">new</span>}
            </span>
          ))}
          {hasMore && (
            <span
              className="px-2 py-1 bg-gray-200 text-gray-700 rounded text-xs cursor-pointer relative"
              onMouseEnter={() => setShowTooltip(true)}
              onMouseLeave={() => setShowTooltip(false)}
            >
              ...
              {showTooltip && (
                <div className="absolute left-0 top-6 bg-white border rounded shadow-lg p-2 text-xs z-30">
                  {favorites.map((fav, idx) => (
                    <div key={fav}>{fav}</div>
                  ))}
                </div>
              )}
            </span>
          )}
        </div>
      )}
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
          <div className="px-4 pb-4 flex justify-end items-center">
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
          </div>
        </div>
      </div>
    </div>
  );
}
