import React, { useState, useEffect, useRef, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import SearchBar from "../components/SearchBar";
import SummaryCard from "../components/SummaryCard";
import ConfirmModal from "../components/ConfirmModal";
import NewArticlesDivider from "../components/NewArticlesDivider";

export default function Home() {
  const navigate = useNavigate();

  // 핵심 상태 변수들
  const [results, setResults] = useState([]);
  const [favorites, setFavorites] = useState([]);
  const [personalizedNews, setPersonalizedNews] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [summaryType, setSummaryType] = useState(3);
  const [user, setUser] = useState(null);
  const [currentKeyword, setCurrentKeyword] = useState("");
  const [lastViewedIndex, setLastViewedIndex] = useState(0);
  const [showPersonalized, setShowPersonalized] = useState(true);
  const [showAddFavorite, setShowAddFavorite] = useState(false);
  const [lastSearchKeyword, setLastSearchKeyword] = useState("");
  const [showConfirmModal, setShowConfirmModal] = useState(false);
  const [modalConfig, setModalConfig] = useState({});
  const [firstNewArticleIndex, setFirstNewArticleIndex] = useState(-1);
  const [lastLogin, setLastLogin] = useState(null);
  const [savedLastLogin, setSavedLastLogin] = useState(localStorage.getItem("last_login") || null);
  const [isInitialLoading, setIsInitialLoading] = useState(true);
  const [isFromFavoriteSearch, setIsFromFavoriteSearch] = useState(false); // 즐겨찾기 검색 여부
  const isFromFavoriteSearchRef = useRef(false); // 렌더링 시점의 즐겨찾기 검색 여부 (동기적)

  // 중복 API 호출 방지
  const [isLoadingPersonalizedNews, setIsLoadingPersonalizedNews] = useState(false);
  const isLoadingPersonalizedNewsRef = useRef(false);

  // DOM 참조
  const cardRefs = useRef([]);
  const timelineContainerRef = useRef(null);

  const categories = ["정치", "스포츠", "연예", "경제", "사회", "KO"];

  useEffect(() => {
    let isComponentMounted = true; // cleanup 플래그

    const initializeUser = async () => {
      if (!isComponentMounted) return;

      let currentSavedLastLogin = null;

      // 사용자 정보 로드
      const userData = localStorage.getItem("user");
      if (userData) {
        const user = JSON.parse(userData);
        if (!isComponentMounted) return;
        setUser(user);

        // 사용자의 요약 설정 로드
        if (user.preferred_summary_type) {
          setSummaryType(user.preferred_summary_type);
        }

        // 이전 로그인 시간(localStorage) 활용
        const lastLoginStored = localStorage.getItem("last_login");
        if (lastLoginStored) {
          setSavedLastLogin(lastLoginStored);
          currentSavedLastLogin = lastLoginStored;
        } else {
          // 현재 로그인 시간 저장 (백엔드에서 받아옴)
          currentSavedLastLogin = await saveCurrentLoginTime();
          if (currentSavedLastLogin) {
            setSavedLastLogin(currentSavedLastLogin);
            localStorage.setItem("last_login", currentSavedLastLogin);
          }
        }
      }

      if (!isComponentMounted) return;

      // 마지막 검색 키워드 복원
      const savedKeyword = localStorage.getItem("lastSearchKeyword");
      if (savedKeyword) {
        setLastSearchKeyword(savedKeyword);
      }

      // 데이터 로드
      await loadFavorites();
      if (!isComponentMounted) return;

      await loadPersonalizedNews(currentSavedLastLogin);
      // 개인화 뉴스 new 상태 콘솔 출력
      setTimeout(() => {
        if (Array.isArray(personalizedNews)) {
          console.log("개인화 뉴스 new 상태 확인");
          personalizedNews.forEach(article => {
            console.log("is_new_favorite:", article.is_new_favorite, "title:", article.title, "favorites:", article.favorites, "published:", article.published);
          });
        }
      }, 1000);
      if (!isComponentMounted) return;

      await loadUserSummaryPreference();

      if (!isComponentMounted) return; // cleanup 확인

      console.log("🎉 초기 로딩 완료");
      setIsInitialLoading(false);
    };

    initializeUser();

    // cleanup function
    return () => {
      isComponentMounted = false;
    };
  }, []); // dependency array 유지

  // 스크롤 위치 복원
  useEffect(() => {
    if (results.length > 0 && lastViewedIndex > 0) {
      const targetIndex = Math.min(lastViewedIndex, results.length - 1);
      scrollToCard(targetIndex);
    }
  }, [results, lastViewedIndex]);

  // 스크롤 위치를 특정 카드로 이동
  const scrollToCard = useCallback((index) => {
    if (cardRefs.current[index]) {
      cardRefs.current[index].scrollIntoView({
        behavior: 'smooth',
        block: 'start'
      });
    }
  }, []);

  // 카드가 화면에 보일 때 마지막 조회 위치 업데이트
  const updateLastViewedIndex = useCallback(async (index) => {
    if (user && currentKeyword) {
      try {
        await fetch("http://127.0.0.1:8000/user/update-viewed", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...getAuthHeaders()
          },
          body: JSON.stringify({
            keyword: currentKeyword,
            index: index
          })
        });
      } catch (error) {
        console.error("마지막 조회 위치 업데이트 오류:", error);
      }
    }
  }, [user, currentKeyword]);

  const getAuthHeaders = () => {
    const token = localStorage.getItem("access_token");
    return token ? { "Authorization": `Bearer ${token}` } : {};
  };

  // 사용자 접근 시 현재 DB의 로그인 시간을 변수에 저장
  const saveCurrentLoginTime = async () => {
    const token = localStorage.getItem("access_token");
    if (!token) return null;

    try {
      const response = await fetch("http://127.0.0.1:8000/user/get-login-time", {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        }
      });
      if (response.status === 401) {
        localStorage.removeItem("access_token");
        window.location.href = "/login";
        return;
      }
      if (response.ok) {
        const data = await response.json();
        if (data.last_login) {
          setSavedLastLogin(data.last_login);
          console.log("현재 로그인 시간 저장됨:", data.last_login);
          return data.last_login; // 로그인 시간 반환
        }
      }
    } catch (error) {
      console.error("로그인 시간 조회 오류:", error);
    }
    return null; // 실패 시 null 반환
  };

  // 가장 오래된 뉴스(맨 마지막 카드)로 스크롤 (개인화된 뉴스용)
  const scrollToOldestNews = () => {
    console.log("🏁 가장 오래된 개인화 뉴스로 스크롤 시작");
    console.log("personalizedNews.length:", personalizedNews.length);

    if (personalizedNews.length > 0) {
      // 가장 마지막 인덱스 계산 (0부터 시작하므로 length - 1)
      const lastIndex = personalizedNews.length - 1;
      console.log("마지막 인덱스:", lastIndex);

      // cardRefs에서 마지막 카드 찾기
      const lastCard = cardRefs.current[lastIndex];
      console.log("마지막 카드 ref:", lastCard);

      if (lastCard) {
        try {
          lastCard.scrollIntoView({
            behavior: 'smooth',
            block: 'end',
            inline: 'nearest'
          });
          console.log("✅ 가장 오래된 개인화 뉴스로 스크롤 완료");
        } catch (error) {
          console.error("❌ 스크롤 실패:", error);
          // 대안: 페이지 맨 아래로 스크롤
          window.scrollTo({
            top: document.documentElement.scrollHeight,
            behavior: 'smooth'
          });
          console.log("🔧 대안 스크롤: 페이지 맨 아래");
        }
      } else {
        console.log("⚠️ 마지막 카드 ref를 찾을 수 없음");
        // 대안: 페이지 맨 아래로 스크롤
        window.scrollTo({
          top: document.documentElement.scrollHeight,
          behavior: 'smooth'
        });
        console.log("🔧 대안 스크롤: 페이지 맨 아래");
      }
    } else {
      console.log("⚠️ 개인화된 뉴스가 없음");
    }
  };

  // 개인화된 뉴스 배열을 직접 받아서 스크롤하는 함수 (상태 업데이트 지연 문제 해결)
  const scrollToOldestPersonalizedNews = (articles) => {
    console.log("🏁 개인화된 뉴스로 직접 스크롤 시작");
    console.log("- articles.length:", articles.length);
    console.log("- cardRefs.current.length:", cardRefs.current.length);
    console.log("- cardRefs.current 내용:", cardRefs.current);
    console.log("- showPersonalized:", showPersonalized);
    console.log("- 현재 스크롤 위치:", window.pageYOffset);
    console.log("- 페이지 전체 높이:", document.documentElement.scrollHeight);
    console.log("- 화면 높이:", window.innerHeight);

    if (articles.length > 0) {
      const lastIndex = articles.length - 1;
      console.log("- 마지막 인덱스:", lastIndex);
      console.log("- 스크롤 시도할 카드 인덱스:", lastIndex);

      // 추가 지연시간으로 DOM 완전 렌더링 보장
      console.log("🕐 500ms 추가 대기 시작...");
      setTimeout(() => {
        console.log("🕐 500ms 추가 대기 완료");
        console.log("- 재시도: cardRefs.current.length:", cardRefs.current.length);
        console.log("- 재시도: cardRefs.current 내용:", cardRefs.current);

        const lastCard = cardRefs.current[lastIndex];
        console.log("- 마지막 카드 ref:", lastCard);
        console.log("- 마지막 카드 타입:", typeof lastCard);
        console.log("- 마지막 카드가 DOM 요소인가?:", lastCard instanceof Element);

        if (lastCard) {
          console.log("✅ 카드 발견! 스크롤 시도 중...");
          console.log("- 카드 정보:", {
            tagName: lastCard.tagName,
            className: lastCard.className,
            offsetTop: lastCard.offsetTop,
            offsetHeight: lastCard.offsetHeight,
            getBoundingClientRect: lastCard.getBoundingClientRect()
          });

          try {
            console.log("🚀 scrollIntoView 실행 중...");
            lastCard.scrollIntoView({
              behavior: 'smooth',
              block: 'end',
              inline: 'nearest'
            });
            console.log("✅ scrollIntoView 명령 완료");

            // 스크롤 실행 후 위치 확인
            setTimeout(() => {
              console.log("📍 스크롤 후 위치:", window.pageYOffset);
              console.log("📍 스크롤 변화량:", window.pageYOffset);
            }, 1000);

            console.log("✅ 개인화된 뉴스로 직접 스크롤 완료");
          } catch (error) {
            console.error("❌ 직접 스크롤 실패:", error);
            console.log("🔧 대안 스크롤 시도: 페이지 맨 아래");

            // 대안: 페이지 맨 아래로 스크롤
            const targetY = document.documentElement.scrollHeight - window.innerHeight;
            console.log("- 대안 스크롤 목표 위치:", targetY);

            window.scrollTo({
              top: targetY,
              behavior: 'smooth'
            });
            console.log("🔧 대안 스크롤 명령 실행");

            setTimeout(() => {
              console.log("📍 대안 스크롤 후 위치:", window.pageYOffset);
            }, 1000);
          }
        } else {
          console.log("⚠️ 마지막 카드 ref를 여전히 찾을 수 없음");
          console.log("📋 현재 cardRefs 상세 상태:");
          cardRefs.current.forEach((ref, index) => {
            console.log(`  [${index}]:`, ref ? {
              tagName: ref.tagName,
              className: ref.className,
              id: ref.id
            } : "null");
          });

          console.log("🔧 대안 스크롤 시도: 페이지 맨 아래");
          // 대안: 페이지 맨 아래로 스크롤
          const targetY = document.documentElement.scrollHeight - window.innerHeight;
          console.log("- 대안 스크롤 목표 위치:", targetY);

          window.scrollTo({
            top: targetY,
            behavior: 'smooth'
          });
          console.log("🔧 대안 스크롤 명령 실행");
        }
      }, 500); // 추가 500ms 대기
    } else {
      console.log("⚠️ 전달받은 기사 배열이 비어있음");
    }
  };

  // 검색 결과에서 가장 오래된 뉴스로 스크롤
  const scrollToOldestSearchResult = () => {
    console.log("🏁 검색 결과 중 가장 오래된 뉴스로 스크롤 시작");
    console.log("- results.length:", results.length);
    console.log("- cardRefs.current 길이:", cardRefs.current.length);

    if (results.length > 0) {
      // 가장 마지막 인덱스 계산
      const lastIndex = results.length - 1;
      console.log("- 검색 결과 마지막 인덱스:", lastIndex);

      // 조금 기다린 후 다시 시도 (DOM 완전 렌더링 대기)
      setTimeout(() => {
        console.log("- 재시도: cardRefs.current 길이:", cardRefs.current.length);

        // cardRefs에서 마지막 카드 찾기
        const lastCard = cardRefs.current[lastIndex];
        console.log("- 검색 결과 마지막 카드 ref:", lastCard);

        if (lastCard) {
          try {
            lastCard.scrollIntoView({
              behavior: 'smooth',
              block: 'end',
              inline: 'nearest'
            });
            console.log("✅ 검색 결과 중 가장 오래된 뉴스로 스크롤 완료");
          } catch (error) {
            console.error("❌ 검색 결과 스크롤 실패:", error);
            // 대안: 페이지 맨 아래로 스크롤
            window.scrollTo({
              top: document.documentElement.scrollHeight,
              behavior: 'smooth'
            });
            console.log("🔧 대안 스크롤: 페이지 맨 아래");
          }
        } else {
          console.log("⚠️ 검색 결과 마지막 카드 ref를 찾을 수 없음");
          console.log("📋 현재 cardRefs 상태:");
          cardRefs.current.forEach((ref, index) => {
            console.log(`  [${index}]:`, ref);
          });

          // 대안: 페이지 맨 아래로 스크롤
          window.scrollTo({
            top: document.documentElement.scrollHeight,
            behavior: 'smooth'
          });
          console.log("🔧 대안 스크롤: 페이지 맨 아래");
        }
      }, 500); // 추가 대기시간
    } else {
      console.log("⚠️ 검색 결과가 없음");
    }
  };

  // 구분선으로 스크롤하는 함수
  const scrollToDivider = (firstNewArticleIndex) => {
    console.log("🔍 구분선 스크롤 시도 중...");
    console.log("- cardRefs.current:", cardRefs.current);
    console.log("- first_new_article_index:", firstNewArticleIndex);
    console.log("- cardRefs.current 길이:", cardRefs.current.length);

    // firstNewArticleIndex가 0 또는 -1이면 분리선이 없음
    if (firstNewArticleIndex <= 0) {
      if (firstNewArticleIndex === 0) {
        console.log("ℹ️ 모든 기사가 새 기사 - 페이지 맨 위로 스크롤");
        window.scrollTo({ top: 0, behavior: 'smooth' });
      } else {
        console.log("ℹ️ 모든 기사가 오래된 기사 - 스크롤 없음");
      }
      return;
    }

    // 분리선 ref 키 계산 (firstNewArticleIndex - 0.5)
    const dividerRefKey = firstNewArticleIndex - 0.5;
    const dividerRef = cardRefs.current[dividerRefKey];

    console.log("- dividerRefKey:", dividerRefKey);
    console.log("- dividerRef:", dividerRef);

    if (dividerRef) {
      console.log("✅ 구분선 발견, 스크롤 시작");
      dividerRef.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
        inline: 'nearest'
      });
      console.log("✅ 구분선으로 기본 스크롤 완료");
      // 추가로 정확한 위치 조정 (옵션)
      setTimeout(() => {
        try {
          const rect = dividerRef.getBoundingClientRect();
          const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
          const windowHeight = window.innerHeight;
          const targetY = rect.top + scrollTop - (windowHeight * 0.33);
          window.scrollTo({
            top: Math.max(0, targetY),
            behavior: 'smooth'
          });
          console.log("✅ 구분선 위치 미세 조정 완료");
        } catch (adjustError) {
          console.error("❌ 위치 조정 실패:", adjustError);
        }
      }, 500);
    } else {
      console.log("⚠️ 구분선 ref를 찾을 수 없음");
      console.log("📋 현재 cardRefs 상태:");
      Object.keys(cardRefs.current).forEach(key => {
        console.log(`  [${key}]:`, cardRefs.current[key]);
      });
      // 대안: 해당 기사 또는 마지막 카드로 스크롤
      const articleRef = cardRefs.current[safeIndex];
      if (articleRef) {
        articleRef.scrollIntoView({ behavior: 'smooth', block: 'center' });
        console.log("🔧 대안: 해당 기사로 스크롤");
      } else {
        const lastCard = cardRefs.current[results.length - 1];
        if (lastCard) {
          lastCard.scrollIntoView({ behavior: 'smooth', block: 'end' });
          console.log("🔧 대안: 마지막 카드로 스크롤");
        } else {
          window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'smooth' });
          console.log("🔧 대안: 페이지 맨 아래로 스크롤");
        }
      }
    }
  };

  const loadFavorites = async () => {
    // 토큰이 없으면 즐겨찾기를 로드하지 않음
    const token = localStorage.getItem("access_token");
    if (!token) {
      return;
    }

    try {
      // 저장된 이전 로그인 시간을 파라미터로 전달
      const params = new URLSearchParams();
      if (savedLastLogin) {
        params.append("original_last_login", savedLastLogin);
      }
      
      const response = await fetch(`http://127.0.0.1:8000/user/favorites?${params.toString()}`, {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        }
      });
      if (response.status === 401) {
        localStorage.removeItem("access_token");
        window.location.href = "/login";
        return;
      }

      if (response.ok) {
        const data = await response.json();
        console.log("🔍 즐겨찾기 데이터 로드:", data.favorites);
        data.favorites.forEach(fav => {
          console.log(`  - ${fav.keyword}: is_new=${fav.is_new}, created_at=${fav.created_at}`);
        });
        setFavorites(data.favorites);
      }
    } catch (error) {
      console.error("즐겨찾기 로드 오류:", error);
    }
  };

  // 로그인 시간 업데이트 없이 개인화된 뉴스만 새로고침
  const refreshPersonalizedNews = async () => {
    const token = localStorage.getItem("access_token");
    console.log("🔄 refreshPersonalizedNews 시작 (로그인 시간 업데이트 없음)");
    console.log("- 현재 로딩 중 (state):", isLoadingPersonalizedNews);
    console.log("- 현재 로딩 중 (ref):", isLoadingPersonalizedNewsRef.current);

    if (!token || isLoadingPersonalizedNewsRef.current) {
      console.log("❌ 토큰이 없거나 이미 로딩 중이므로 새로고침 중단");
      return;
    }

    isLoadingPersonalizedNewsRef.current = true; // 강력한 중복 호출 방지
    setIsLoadingPersonalizedNews(true); // UI 상태도 업데이트

    try {
      // 즐겨찾기 확인
      const favResponse = await fetch("http://127.0.0.1:8000/user/favorites", {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        }
      });
      if (favResponse.status === 401) {
        localStorage.removeItem("access_token");
        window.location.href = "/login";
        return;
      }

      if (favResponse.ok) {
        const favData = await favResponse.json();
        const userFavorites = favData.favorites || [];

        if (userFavorites.length > 0) {
          setIsLoading(true);

          // 개인화된 뉴스 로딩 (로그인 시간 업데이트 없음)
          const response = await fetch("http://127.0.0.1:8000/user/personalized-news", {
            method: "GET",
            headers: {
              "Content-Type": "application/json",
              ...getAuthHeaders()
            }
          });
          if (response.status === 401) {
            localStorage.removeItem("access_token");
            window.location.href = "/login";
            return;
          }

          if (response.ok) {
            const data = await response.json();
            const articles = data.articles || [];
            console.log("📰 개인화 뉴스 새로고침 완료:", articles.length, "개");

            setPersonalizedNews(articles);

            if (data.last_login) {
              setLastLogin(data.last_login);
            }
            if (data.first_new_article_index !== undefined) {
              setFirstNewArticleIndex(data.first_new_article_index);
            }
          }

          setIsLoading(false);
          setIsLoadingPersonalizedNews(false); // 중복 호출 방지 해제
          isLoadingPersonalizedNewsRef.current = false; // ref도 해제
        } else {
          setPersonalizedNews([]);
          setIsLoadingPersonalizedNews(false); // 중복 호출 방지 해제
          isLoadingPersonalizedNewsRef.current = false; // ref도 해제
        }
      }
    } catch (error) {
      console.error("개인화된 뉴스 새로고침 오류:", error);
      setIsLoading(false);
      setIsLoadingPersonalizedNews(false); // 중복 호출 방지 해제
      isLoadingPersonalizedNewsRef.current = false; // ref도 해제
    }
  };

  const loadPersonalizedNews = async (currentSavedLastLogin = null) => {
    const token = localStorage.getItem("access_token");
    const callId = Date.now(); // 고유 호출 ID
    console.log(`🔄 [${callId}] loadPersonalizedNews 시작`);
    console.log("- token 존재:", !!token);
    console.log("- 전달받은 savedLastLogin:", currentSavedLastLogin);
    console.log("- 현재 로딩 중 (state):", isLoadingPersonalizedNews);
    console.log("- 현재 로딩 중 (ref):", isLoadingPersonalizedNewsRef.current);
    console.log("- 호출 스택:", new Error().stack?.split('\n').slice(1, 4).join('\n'));

    if (!token || isLoadingPersonalizedNewsRef.current) {
      console.log(`❌ [${callId}] 토큰이 없거나 이미 로딩 중이므로 개인화 뉴스 로드 중단`);
      return;
    }

    isLoadingPersonalizedNewsRef.current = true; // 강력한 중복 호출 방지
    setIsFromFavoriteSearch(false); // 개인화 뉴스는 즐겨찾기 검색이 아님
    setIsLoadingPersonalizedNews(true); // UI 상태도 업데이트
    console.log(`✅ [${callId}] 로딩 시작 - ref 설정됨`);

    try {
      console.log("🔍 즐겨찾기 확인 중...");
      // 즐겨찾기가 있는지 먼저 확인
      const favResponse = await fetch("http://127.0.0.1:8000/user/favorites", {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        }
      });
      if (favResponse.status === 401) {
        localStorage.removeItem("access_token");
        window.location.href = "/login";
        return;
      }

      if (favResponse.ok) {
        const favData = await favResponse.json();
        const userFavorites = favData.favorites || [];
        console.log("📋 즐겨찾기 조회 결과:", userFavorites.length, "개");

        // 즐겨찾기가 있을 때만 로딩 상태 표시하고 개인화된 뉴스 로드
        if (userFavorites.length > 0) {
          console.log("✅ 즐겨찾기 있음 - 개인화 뉴스 로딩 시작");
          setIsLoading(true);

          // 이전 로그인 시간(currentSavedLastLogin)을 쿼리 파라미터로 전달
          const response = await fetch(
            `http://127.0.0.1:8000/user/personalized-news?prev_login=${encodeURIComponent(currentSavedLastLogin || "")}`,
            {
              method: "GET",
              headers: {
                "Content-Type": "application/json",
                ...getAuthHeaders()
              }
            }
          );
          if (response.status === 401) {
            localStorage.removeItem("access_token");
            window.location.href = "/login";
            return;
          }

          if (response.ok) {
            const data = await response.json();
            // 방어적 처리: data가 null이거나 articles가 없으면 빈 배열로 처리
            const articles = (data && Array.isArray(data.articles)) ? data.articles : [];
            const lastLogin = (data && data.last_login) ? data.last_login : null;
            const firstNewArticleIndex = (data && typeof data.first_new_article_index === "number") ? data.first_new_article_index : -1;
            console.log("📰 개인화 뉴스 로드 결과:", articles.length, "개");
            console.log("📊 뉴스 데이터:", {
              articles_count: articles.length,
              last_login: lastLogin,
              first_new_article_index: firstNewArticleIndex
            });

            setPersonalizedNews(articles);
            if (lastLogin) {
              setLastLogin(lastLogin);
            }
            setFirstNewArticleIndex(firstNewArticleIndex);

            // 뉴스 로딩 완료 후 로그인 시간 교환
            console.log("🔍 스크롤 조건 확인:");
            console.log("- articles.length:", articles.length);
            console.log("- currentSavedLastLogin:", currentSavedLastLogin);
            console.log("- 조건 만족 여부:", articles.length > 0 && currentSavedLastLogin);

            // localStorage 기반 로그인 시간 업데이트 플래그 확인
            const hasUpdatedLoginTime = localStorage.getItem("loginTimeUpdated");

            if (articles.length > 0 && currentSavedLastLogin && !hasUpdatedLoginTime) {
              console.log("✅ 스크롤 조건 만족 - 로그인 시간 교환 및 스크롤 진행");
              localStorage.setItem("loginTimeUpdated", "true"); // 전역 플래그 설정
              setLoginTimeUpdated(true); // 로컬 상태도 업데이트
              console.log("로그인 시간 처리 완료 - 백엔드에서 자동 관리됨");
              // 초기 로딩 완료 후 가장 오래된 뉴스(맨 마지막)로 스크롤
              console.log("🎯 스크롤 타이머 설정 중...");
              setTimeout(() => {
                console.log("🎯 초기 로딩 완료 - 가장 오래된 뉴스로 스크롤 시작");
                console.log("- articles.length:", articles.length);
                console.log("- personalizedNews.length:", personalizedNews.length);
                console.log("- cardRefs.current.length:", cardRefs.current.length);
                console.log("- cardRefs.current:", cardRefs.current);
                console.log("- showPersonalized:", showPersonalized);
                console.log("- isLoading:", isLoading);
                console.log("- isInitialLoading:", isInitialLoading);
                // personalizedNews 상태 업데이트가 완료되었는지 재확인
                if (articles.length > 0) {
                  console.log("✅ 기사가 있음 - scrollToOldestPersonalizedNews 호출");
                  scrollToOldestPersonalizedNews(articles);
                } else {
                  console.log("⚠️ 기사가 없어서 스크롤하지 않음");
                }
              }, 1000); // 1초로 증가
            } else if (articles.length > 0 && hasUpdatedLoginTime) {
              console.log("✅ 로그인 시간이 이미 업데이트됨 - 스크롤만 실행");
              setTimeout(() => {
                console.log("🎯 이미 업데이트된 상태에서 스크롤 시작");
                if (articles.length > 0) {
                  console.log("✅ 기사가 있음 - scrollToOldestPersonalizedNews 호출");
                  scrollToOldestPersonalizedNews(articles);
                }
              }, 1000);
            } else if (articles.length > 0) {
              console.log("⚠️ 기사는 있지만 savedLastLogin이 없어서 스크롤하지 않음");
              console.log("- 즐겨찾기 뉴스는 있지만 초기 스크롤은 건너뜀");
            } else {
              console.log("⚠️ 기사가 없어서 스크롤 조건 불만족");
            }
          }

          setIsLoading(false);
          setIsLoadingPersonalizedNews(false); // 중복 호출 방지 해제
          isLoadingPersonalizedNewsRef.current = false; // ref도 해제
          console.log(`✅ [${callId}] 로딩 완료 - ref 해제됨`);
        } else {
          // 즐겨찾기가 없으면 빈 배열로 설정
          setPersonalizedNews([]);
          setIsLoadingPersonalizedNews(false); // 중복 호출 방지 해제
          isLoadingPersonalizedNewsRef.current = false; // ref도 해제
          console.log(`✅ [${callId}] 즐겨찾기 없음 - ref 해제됨`);
        }
      }
    } catch (error) {
      console.error(`❌ [${callId}] 개인화된 뉴스 로드 오류:`, error);
      setIsLoading(false);
      setIsLoadingPersonalizedNews(false); // 중복 호출 방지 해제
      isLoadingPersonalizedNewsRef.current = false; // ref도 해제
      console.log(`✅ [${callId}] 오류 발생 - ref 해제됨`);
    }
  };

  const loadUserSummaryPreference = async () => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      return;
    }

    try {
      const response = await fetch("http://127.0.0.1:8000/user/summary-preference", {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        }
      });

      if (response.ok) {
        const data = await response.json();
        setSummaryType(data.summary_type);
      }
    } catch (error) {
      console.error("사용자 설정 로드 오류:", error);
    }
  };

  const updateSummaryPreference = async (newSummaryType) => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      return;
    }

    try {
      await fetch("http://127.0.0.1:8000/user/summary-preference", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        },
        body: JSON.stringify({ summary_type: newSummaryType })
      });
    } catch (error) {
      console.error("요약 정도 설정 저장 오류:", error);
    }
  };

  const handleSummaryTypeChange = (newSummaryType) => {
    setSummaryType(newSummaryType);
    updateSummaryPreference(newSummaryType);
  };

  const showAddFavoriteModal = () => {
    const keywordToAdd = lastSearchKeyword || localStorage.getItem("lastSearchKeyword");

    if (!keywordToAdd || !keywordToAdd.trim()) {
      alert("추가할 검색 키워드가 없습니다. 먼저 검색을 해주세요.");
      return;
    }

    if (!user) {
      alert("즐겨찾기를 추가하려면 로그인이 필요합니다.");
      return;
    }

    setModalConfig({
      title: "즐겨찾기 추가",
      message: `"${keywordToAdd}"를 즐겨찾기에 추가하시겠습니까?\n\n추가된 키워드는 맞춤 뉴스에서 관련 기사를 자동으로 찾아드립니다.`,
      type: "add",
      onConfirm: () => addToFavorites(keywordToAdd)
    });
    setShowConfirmModal(true);
  };

  const addToFavorites = async (keywordToAdd) => {
    try {
      // 즐겨찾기에 수동으로 추가 (검색 결과 없이도 추가 가능)
      const response = await fetch("http://127.0.0.1:8000/user/favorites", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        },
        body: JSON.stringify({
          keyword: keywordToAdd,
          results_count: results.length,
          last_viewed_index: 0
        })
      });

      const responseData = await response.json();

      if (response.ok) {
        if (responseData.already_exists) {
          alert(`"${keywordToAdd}"는 이미 즐겨찾기에 있습니다.`);
        } else {
          alert(`"${keywordToAdd}"가 즐겨찾기에 추가되었습니다!`);
          loadFavorites(); // 즐겨찾기 목록 새로고침
          // 초기 로딩 완료 후에는 로그인 시간 업데이트 없이 새로고침
          if (!isInitialLoading) {
            refreshPersonalizedNews();
          }
          setShowAddFavorite(false); // 버튼 메뉴 닫기
        }
      } else {
        alert(`즐겨찾기 추가 실패: ${responseData.detail || "알 수 없는 오류"}`);
      }
    } catch (error) {
      console.error("즐겨찾기 추가 오류:", error);
      alert("즐겨찾기 추가 중 오류가 발생했습니다.");
    }
  };

  const showDeleteFavoriteModal = (favoriteId, keyword) => {
    setModalConfig({
      title: "즐겨찾기 삭제",
      message: `"${keyword}"를 즐겨찾기에서 삭제하시겠습니까?\n\n삭제하면 맞춤 뉴스에서 해당 키워드 관련 기사가 더 이상 표시되지 않습니다.`,
      type: "delete",
      onConfirm: () => deleteFavorite(favoriteId, keyword)
    });
    setShowConfirmModal(true);
  };

  const deleteFavorite = async (favoriteId, keyword) => {
    try {
      const response = await fetch(`http://127.0.0.1:8000/user/favorites/${favoriteId}`, {
        method: "DELETE",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        }
      });

      if (response.ok) {
        alert(`"${keyword}"가 즐겨찾기에서 삭제되었습니다.`);
        loadFavorites(); // 즐겨찾기 목록 새로고침
        // 초기 로딩 완료 후에는 로그인 시간 업데이트 없이 새로고침
        if (!isInitialLoading) {
          refreshPersonalizedNews();
        }
      }
    } catch (error) {
      console.error("즐겨찾기 삭제 오류:", error);
      alert("즐겨찾기 삭제 중 오류가 발생했습니다.");
    }
  };

  const handleSearch = async (keyword, isFromFavorite = false) => {
    // 초기 로딩 중이거나 이미 로딩 중이면 검색 비활성화
    if (isInitialLoading || isLoading) {
      console.log("로딩 중이므로 검색이 비활성화됩니다.");
      return;
    }

    setIsLoading(true);
    setCurrentKeyword(keyword);
    setLastSearchKeyword(keyword); // 마지막 검색 키워드 저장
    
    // 즐겨찾기 검색 플래그를 즉시 ref에 설정 (동기적)
    isFromFavoriteSearchRef.current = isFromFavorite;
    setIsFromFavoriteSearch(isFromFavorite); // 상태도 업데이트
    setShowPersonalized(false); // 검색 시작 시 맞춤 뉴스 숨기기

    console.log("🚀 검색 시작");
    console.log("- keyword:", keyword);
    console.log("- isFromFavorite:", isFromFavorite);
    console.log("- isFromFavoriteSearchRef.current:", isFromFavoriteSearchRef.current);

    // 로컬 스토리지에도 저장 (페이지 새로고침 시에도 유지)
    localStorage.setItem("lastSearchKeyword", keyword);

    const encodedKeyword = encodeURIComponent(keyword);

    try {
      // 즐겨찾기 클릭 시에만 저장된 로그인 시간 사용
      const requestBody = {
        keyword: encodedKeyword,
        summary_type: summaryType
      };

      // 즐겨찾기 클릭 시에만 저장된 로그인 시간을 전달
      if (isFromFavorite && savedLastLogin) {
        requestBody.original_last_login = savedLastLogin;
        console.log("즐겨찾기 검색 - 저장된 로그인 시간 사용:", savedLastLogin);
      } else if (isFromFavorite) {
        console.log("즐겨찾기 검색이지만 저장된 로그인 시간이 없음");
      } else {
        console.log("일반 검색 - 로그인 시간 사용하지 않음");
      }

      const response = await fetch(`http://127.0.0.1:8000/search`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders()
        },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        console.error("검색 요청 실패:", response.statusText);
        throw new Error("API 요청 실패");
      }

      const data = await response.json();

      const newResult = data.articles.map((article) => ({
        title: article.title,
        summary: article.summary,
        link: article.link,
        published: article.published,
        favorites: article.favorites || [],
        is_new_favorite: article.is_new_favorite || false
      }));

      // ref는 이미 검색 시작 시 설정됨
      // 결과 설정
      setResults(newResult);
      setLastViewedIndex(data.last_viewed_index || 0);
      // first_new_article_index가 0일 수 있으므로 명시적으로 체크
      setFirstNewArticleIndex(data.first_new_article_index !== undefined ? data.first_new_article_index : -1);
      setLastLogin(data.last_login);

      // 카드 참조 배열 초기화
      cardRefs.current = [];
      
      console.log("🎯 상태 업데이트 완료");
      console.log("- isFromFavoriteSearch 설정:", isFromFavorite);
      console.log("- firstNewArticleIndex 설정:", data.first_new_article_index);

      console.log("🎯 검색 결과 처리");
      console.log("- isFromFavorite:", isFromFavorite);
      console.log("- savedLastLogin:", savedLastLogin);
      console.log("- first_new_article_index:", data.first_new_article_index);
      console.log("- last_login:", data.last_login);
      console.log("- articles:", data.articles.length);
      
      // 기사 발행 시간 확인
      if (data.articles.length > 0) {
        console.log("📅 기사 발행 시간 샘플:");
        data.articles.slice(0, 3).forEach((article, idx) => {
          console.log(`  [${idx}] ${article.title?.substring(0, 30)}... 발행: ${article.published}`);
        });
      }

      // 즐겨찾기 클릭 시에만 분기선 스크롤 처리
      if (isFromFavorite) {
        console.log("✅ 즐겨찾기 검색으로 확인됨");
        setTimeout(() => {
          console.log("🎯 DOM 렌더링 완료 후 즐겨찾기 스크롤 확인");
          console.log("- cardRefs.current 길이:", cardRefs.current.length);
          console.log("- results 길이:", newResult.length);
          console.log("- firstNewArticleIndex:", data.first_new_article_index);

          if (data.first_new_article_index !== undefined && data.first_new_article_index >= 0) {
            // 즐겨찾기 클릭 시에만 구분선으로 스크롤
            console.log(`🎯 즐겨찾기 - 구분선 위치로 스크롤: ${data.first_new_article_index}`);
            scrollToDivider(data.first_new_article_index);
          } else {
            console.log("📰 즐겨찾기 검색 - 구분선 없음 (모든 기사가 새 기사이거나 모두 오래된 기사)");
            console.log("  → first_new_article_index === -1: 모든 기사가 로그인 시간 이전");
            console.log("  → first_new_article_index === 0: 모든 기사가 로그인 시간 이후");
          }
        }, 1000);
      } else {
        console.log("📰 일반 검색 - 자동 스크롤 없음");
      }

      // 즐겨찾기 및 개인화된 뉴스 새로고침은 하지 않음 (수동으로 추가할 수 있도록)
      // setShowPersonalized(false)는 이미 검색 시작 시 호출됨
    } catch (error) {
      console.error("API 요청 중 오류 발생:", error);
      alert("검색 중 오류가 발생했습니다. 다시 시도해주세요.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("isLoggedIn");
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");
    localStorage.removeItem("loginTimeUpdated"); // 로그인 시간 업데이트 플래그 제거
    window.location.href = "/";
  };

  return (
    <div className="flex h-screen bg-gray-50">
      {/* 좌측 히스토리 */}
      <aside className="w-1/6 bg-white p-4 border-r shadow-sm overflow-y-auto">
        <div className="mb-4">
          <h2 className="font-bold text-lg mb-2 text-gray-800">� 사용자</h2>
          {user && (
            <div className="text-sm text-gray-600 mb-4">
              <p className="font-medium">{user.name}</p>
              <p className="text-xs">{user.email}</p>
            </div>
          )}
        </div>

        <div className="mb-4">
          <button
            onClick={() => {
              if (lastSearchKeyword && lastSearchKeyword.trim()) {
                showAddFavoriteModal();
              } else {
                setShowAddFavorite(!showAddFavorite);
              }
            }}
            className={`w-full px-3 py-2 rounded transition text-sm ${
              lastSearchKeyword && lastSearchKeyword.trim()
                ? "bg-green-500 text-white hover:bg-green-600"
                : "bg-gray-400 text-white"
            }`}
            title={lastSearchKeyword ? `"${lastSearchKeyword}" 즐겨찾기에 추가` : "먼저 검색해주세요"}
          >
            ⭐ {lastSearchKeyword && lastSearchKeyword.trim() ? `"${lastSearchKeyword}" 추가` : "즐겨찾기 추가"}
          </button>
          {showAddFavorite && (!lastSearchKeyword || !lastSearchKeyword.trim()) && (
            <div className="mt-2 text-xs text-gray-600 bg-yellow-50 p-2 rounded border border-yellow-200">
              <p className="mb-1">💡 즐겨찾기 추가 방법:</p>
              <p>1. 키워드를 검색해주세요</p>
              <p>2. 이 버튼을 다시 클릭하면 즐겨찾기에 추가됩니다</p>
            </div>
          )}
        </div>

        <h2 className="font-bold text-lg mb-4 text-gray-800">⭐ 즐겨찾기</h2>
        <ul className="text-sm space-y-2 text-gray-700">
          {favorites.length === 0 && <li className="text-gray-400">즐겨찾기 없음</li>}
          {favorites.map((favorite) => (
            <li
              key={favorite._id}
              className={`group relative px-2 py-1 rounded transition flex items-center ${
                isInitialLoading || isLoading
                  ? 'cursor-not-allowed opacity-50'
                  : favorite.is_new
                    ? 'bg-yellow-100 border border-yellow-300'
                    : 'cursor-pointer hover:bg-gray-200'
              }`}
            >
              <span
                className="flex-1 truncate flex items-center gap-2"
                onClick={() => {
                  if (!isInitialLoading && !isLoading) {
                    handleSearch(favorite.keyword, true);
                    // 클릭 시 new/노란색 배경 해제
                    favorite.is_new = false;
                    setFavorites([...favorites]);
                  }
                }}
                style={{ cursor: 'pointer', userSelect: 'none' }}
              >
                {favorite.keyword}
                {favorite.is_new && (
                  <span className="ml-1 px-2 py-0.5 rounded bg-yellow-300 text-yellow-900 text-xs font-bold" style={{ cursor: 'pointer', userSelect: 'none' }}>NEW</span>
                )}
              </span>
              <button
                onClick={() => {
                  if (!isInitialLoading && !isLoading) {
                    showDeleteFavoriteModal(favorite._id, favorite.keyword);
                  }
                }}
                className={`ml-2 text-red-500 transition-opacity text-xs ${
                  isInitialLoading || isLoading
                    ? 'opacity-30 cursor-not-allowed'
                    : 'opacity-0 group-hover:opacity-100 hover:text-red-700'
                }`}
                title="삭제"
                disabled={isInitialLoading || isLoading}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      </aside>

      {/* 우측 메인 */}
      <main className="flex-1 p-8 overflow-y-auto bg-gray-50">
        {/* 상단 컨트롤 패널 */}
        <div className="mb-6 flex justify-between items-start">
          <div className="flex-1">
            {/* 검색 옵션들은 SearchBar에 통합됨 */}
          </div>

          {/* 사용자 메뉴 */}
          <div className="flex gap-3 text-sm">
            <button
              onClick={() => navigate("/change-password")}
              className="text-gray-500 hover:text-gray-700 hover:underline transition-colors"
            >
              비밀번호 변경
            </button>
            <button
              onClick={handleLogout}
              className="text-gray-500 hover:text-gray-700 hover:underline transition-colors"
            >
              로그아웃
            </button>
          </div>
        </div>

        {/* 카테고리 탭 */}
        <nav className="flex flex-wrap gap-2 border-b pb-4 mb-6">
          {categories.map((cat) => (
            <button
              key={cat}
              className={`text-sm px-3 py-1 rounded-full border border-gray-300 transition ${
                isInitialLoading || isLoading
                  ? 'bg-gray-200 cursor-not-allowed opacity-50'
                  : 'bg-gray-50 hover:bg-blue-100'
              }`}
              onClick={() => {
                if (!isInitialLoading && !isLoading) {
                  handleSearch(cat);
                }
              }}
              disabled={isInitialLoading || isLoading}
            >
              {cat}
            </button>
          ))}
        </nav>

        {/* 제목 + 검색창 */}
        <h1 className="text-2xl font-bold mb-6 text-gray-800">
          {showPersonalized ? "맞춤 뉴스" : "스마트 뉴스 검색"}
        </h1>
        <SearchBar
          onSearch={handleSearch}
          summaryType={summaryType}
          onSummaryTypeChange={handleSummaryTypeChange}
          disabled={isInitialLoading || isLoading}
        />

        {/* 로딩 중 메시지 */}
        {isLoading && (
          <div className="text-center text-purple-600 font-medium mt-8 animate-pulse">
            AI가 관련 뉴스를 찾는 중입니다...
          </div>
        )}

        {/* 개인화된 뉴스 */}
        {showPersonalized && personalizedNews.length > 0 && (
          <div className="mt-8">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-gray-800 mb-1">맞춤 뉴스</h2>
                <p className="text-sm text-gray-600">
                  즐겨찾기 키워드를 기반으로 한 맞춤 뉴스 {personalizedNews.length}개
                </p>
              </div>
              <div className="text-sm text-gray-500">
                마지막 로그인 이후 새 뉴스만
              </div>
            </div>

            <div className="relative">
              {personalizedNews.map((article, idx) => (
                <div key={idx} className="relative">
                  <SummaryCard
                    title={article.title}
                    summary={article.summary || article.summary3 || article.summary1}
                    link={article.link}
                    published={article.published}
                    index={idx}
                    cardRef={el => {
                      cardRefs.current[idx] = el;
                    }}
                    favorites={article.favorites || []}
                    isNewFavorite={article.is_new_favorite || false}
                    showFavoriteBadges={true}
                  />
                  {/* matched_keyword 등 카드 외부 키워드 표시 완전 제거 */}
                </div>
              ))}

              {/* 타임라인 끝 마커 */}
              <div className="absolute left-6 bottom-0 w-4 h-4 bg-blue-300 rounded-full border-2 border-white"></div>
            </div>
          </div>
        )}

        {/* 로딩 중 메시지 */}
        {showPersonalized && isLoading && (
          <div className="text-center text-gray-400 mt-10">
            <div className="mb-4">
              <p className="text-lg mb-2">즐겨찾기 뉴스 가져오는 중...</p>
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500 mx-auto"></div>
            </div>
          </div>
        )}

        {/* 개인화된 뉴스가 없을 때 메시지 */}
        {showPersonalized && personalizedNews.length === 0 && !isLoading && (
          <div className="text-center text-gray-400 mt-10">
            <div className="mb-4">
              <p className="text-lg mb-2">맞춤 뉴스를 받으려면 즐겨찾기를 추가해보세요!</p>
              <p className="text-sm">관심 있는 키워드를 검색하면 자동으로 즐겨찾기에 추가됩니다.</p>
            </div>
          </div>
        )}

        {/* 검색 결과 */}
        {!showPersonalized && results.length > 0 && (
          <div className="mt-8">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-gray-800 mb-1">검색 결과</h2>
                <p className="text-sm text-gray-600">
                  총 {results.length}개의 기사를 찾았습니다.
                </p>
              </div>
              <div className="text-sm text-gray-500">
                시간순으로 정렬된 뉴스 타임라인
              </div>
            </div>

            <div className="relative">
              {results.map((res, idx) => {
                // 분리선 표시 조건:
                // 1. 즐겨찾기 검색이어야 함
                // 2. firstNewArticleIndex가 1 이상이어야 함 (0: 모든 기사가 새 기사, -1: 모든 기사가 오래된 기사)
                // 3. 현재 idx가 firstNewArticleIndex와 같아야 함
                const shouldShowDivider = idx === firstNewArticleIndex && firstNewArticleIndex > 0 && isFromFavoriteSearchRef.current;
                
                if (idx === 0) {
                  console.log(`🔍 첫 번째 기사 렌더링 체크:`);
                  console.log(`  - idx: ${idx}`);
                  console.log(`  - firstNewArticleIndex: ${firstNewArticleIndex}`);
                  console.log(`  - results.length: ${results.length}`);
                  console.log(`  - idx === firstNewArticleIndex: ${idx === firstNewArticleIndex}`);
                  console.log(`  - firstNewArticleIndex > 0: ${firstNewArticleIndex > 0}`);
                  console.log(`  - isFromFavoriteSearchRef.current: ${isFromFavoriteSearchRef.current}`);
                  console.log(`  - shouldShowDivider: ${shouldShowDivider}`);
                  if (firstNewArticleIndex === 0) {
                    console.log(`  ℹ️ 모든 기사가 새 기사 - 분리선 불필요`);
                  } else if (firstNewArticleIndex === -1) {
                    console.log(`  ℹ️ 모든 기사가 오래된 기사 - 분리선 불필요`);
                  }
                }
                
                return (
                  <React.Fragment key={idx}>
                    {/* 즐겨찾기 검색일 때만 이전 기사 구분선 표시 (firstNewArticleIndex > 0일 때만) */}
                    {shouldShowDivider && (
                      <div ref={el => {
                        const refKey = idx - 0.5;
                        cardRefs.current[refKey] = el;
                        console.log(`📌 분리선 ref 설정: cardRefs.current[${refKey}]`, el);
                      }}>
                        <NewArticlesDivider lastLogin={lastLogin} />
                      </div>
                    )}

                    <SummaryCard
                      title={res.title}
                      summary={res.summary}
                      link={res.link}
                      published={res.published}
                      index={idx}
                      cardRef={el => cardRefs.current[idx] = el}
                      favorites={res.favorites || []}
                      isNewFavorite={res.is_new_favorite || false}
                      showFavoriteBadges={false}
                    />
                  </React.Fragment>
                );
              })}

              {/* 타임라인 끝 마커 */}
              <div className="absolute left-6 bottom-0 w-4 h-4 bg-gray-300 rounded-full border-2 border-white"></div>
            </div>
          </div>
        )}

        {/* 검색 결과 없음 메시지 */}
        {!showPersonalized && !isLoading && results.length === 0 && currentKeyword && (
          <div className="text-center text-gray-400 mt-10">
            "{currentKeyword}"에 대한 검색 결과가 없습니다.
          </div>
        )}

        {/* 기본 메시지 */}
        {!showPersonalized && !isLoading && results.length === 0 && !currentKeyword && (
          <div className="text-center text-gray-400 mt-10">
            키워드를 입력하거나 카테고리를 선택해보세요.
          </div>
        )}

      </main>

      {/* 확인 모달 */}
      <ConfirmModal
        isOpen={showConfirmModal}
        onClose={() => setShowConfirmModal(false)}
        title={modalConfig.title}
        message={modalConfig.message}
        type={modalConfig.type}
        onConfirm={modalConfig.onConfirm}
      />
    </div>
  );
}
