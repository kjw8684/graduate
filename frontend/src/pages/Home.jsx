import React, { useState } from "react";
import SearchBar from "../components/SearchBar";
import SummaryCard from "../components/SummaryCard";

export default function Home() {
  const [results, setResults] = useState([]);
  const [history, setHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(false);

  const categories = ["정치", "스포츠", "연예", "경제", "사회", "KO"];

  const handleSearch = async (keyword) => {
    setIsLoading(true);

    const encodedKeyword = encodeURIComponent(keyword);

    try {
      const response = await fetch(`http://127.0.0.1:8000/search`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ keyword: encodedKeyword, summary_type : 0}),
      });

      if (!response.ok) {
        console.error("검색 요청 실패:", response.statusText);
        throw new Error("API 요청 실패");
      }

      const mock = await response.json();

      console.log("받은 mock 데이터:", mock);

      // map 함수의 매개변수 이름을 article로 수정
      const newResult = mock.articles.map((article) => ({
        title: article.title,
        summary: article.summary,
        link: article.link,
        published: article.published,
      }));

      setResults(newResult);
      setHistory((prev) => [keyword, ...prev.filter((k) => k !== keyword)]);
    } catch (error) {
      console.error("API 요청 중 오류 발생:", error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-gray-50">
      {/* 좌측 히스토리 */}
      <aside className="w-1/6 bg-white p-4 border-r shadow-sm overflow-y-auto">
        <h2 className="font-bold text-lg mb-4 text-gray-800">📜 History</h2>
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
        <h1 className="text-2xl font-bold mb-6 text-gray-800">질문하신 내용을 요약합니다</h1>
        <SearchBar onSearch={handleSearch} />

        {/* 로딩 중 메시지 */}
        {isLoading && (
          <div className="text-center text-blue-600 font-medium mt-8 animate-pulse">
            요약 중입니다...
          </div>
        )}

        {/* 결과 없음 메시지 */}
        {!isLoading && results.length === 0 && (
          <div className="text-center text-gray-400 mt-10">
            아직 요약 결과가 없습니다. 키워드를 입력하거나 탭을 눌러 시작해보세요.
          </div>
        )}

        {/* 요약 카드 출력 */}
        {results.length > 0 && (
          <div className="mt-8 space-y-4">
            {results.map((res, idx) => (
              <SummaryCard key={idx} title={res.title} summary={res.summary} link={res.link} published={res.published}/>
            ))}
          </div>
        )}
         {/* 로그아웃 버튼 */}
        <button
          onClick={() => {
          localStorage.removeItem("isLoggedIn"); //  상태 제거
          window.location.href = "/"; //  강제 이동
          }}
          className="absolute top-6 right-6 text-sm text-gray-500 hover:underline"
          >
            로그아웃
        </button>
      </main>
    </div>
  );
}
