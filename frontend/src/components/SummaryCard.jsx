import React from "react";

export default function SummaryCard({ title, summary }) {
  return (
    <div className="bg-white p-4 rounded-lg shadow border">
      <h2 className="text-lg font-semibold mb-2 text-gray-800">{title}</h2>
      <pre className="whitespace-pre-wrap text-gray-700 text-sm">{summary}</pre>
    </div>
  );
}
