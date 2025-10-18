import React from "react";

export default function NewArticlesDivider({ lastLogin }) {
  const formatDate = (dateString) => {
    if (!dateString) return "";
    const date = new Date(dateString);
    return date.toLocaleString('ko-KR', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  return (
    <div className="flex items-center my-6 px-4">
      <div className="flex-1 h-px bg-red-500"></div>
      <div className="px-4 py-2 bg-red-50 border border-red-200 rounded-lg shadow-sm">
        <div className="text-red-600 font-semibold text-sm text-center">
          🔴 새로운 뉴스 (마지막 로그인 이후)
        </div>
        {lastLogin && (
          <div className="text-red-500 text-xs text-center mt-1">
            {formatDate(lastLogin)} 이후
          </div>
        )}
      </div>
      <div className="flex-1 h-px bg-red-500"></div>
    </div>
  );
}
