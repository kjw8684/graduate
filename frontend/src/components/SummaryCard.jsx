import React from "react";
import { Link } from "react-router-dom";

export default function SummaryCard({ title, summary, link, published}) {
  const formatDate = (dateString) => {
    const date = new Date(dateString);
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0"); // 월은 0부터 시작하므로 +1
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}년${month}월${day}일`;
  };
  return (
    <div className="bg-white p-4 rounded-lg shadow border">
        <div className="flex justify-between items-center">
          <h2 className="text-lg font-semibold md-2 text-gray-800">{title}</h2>
          <span className="text-xs text-gray-500">{formatDate(published)}</span>
        </div>
      <pre className="whitespace-pre-wrap text-gray-700 text-sm">{summary}</pre>
      <Link to={link} className="text-blue-500 text-xs">{link}</Link>
    </div>
  );
}
