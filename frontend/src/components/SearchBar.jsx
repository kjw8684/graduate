import React, { useState } from "react";

export default function SearchBar({ onSearch }) {
  const [keyword, setKeyword] = useState("");

  const handleSubmit = () => {
    if (keyword.trim()) {
      onSearch(keyword);
      setKeyword("");
    }
  };

  return (
    <div className="flex space-x-2 mt-4">
      <input
        type="text"
        value={keyword}
        onChange={(e) => setKeyword(e.target.value)}
        placeholder="Enter a news topic to summarize..."
        className="flex-1 border rounded px-4 py-2"
      />
      <button
        onClick={handleSubmit}
        className="bg-black text-white px-4 py-2 rounded"
      >
        Summarize
      </button>
    </div>
  );
}
