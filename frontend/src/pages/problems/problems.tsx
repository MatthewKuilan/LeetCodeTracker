import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { API_BASE_URL } from "../../api";
import { useAuth } from "../../context/AuthContext";
import { ProblemNotes } from "../../components/ProblemNotes";
import { ProblemToolBar } from "../../components/ProblemToolBar";
import { TopicBar } from "../../components/TopicBar";
import type { PaginatedProblems, Problem, ProblemDifficulty, ProblemSortBy, SortOrder, Topic } from "../../types/problem";
import styles from "./problem.module.css";

const DEFAULT_PAGE_SIZE = 15;

function getPositiveInt(value: string | null, fallback: number, maximum = Number.MAX_SAFE_INTEGER) {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? Math.min(parsed, maximum) : fallback;
}

export default function ProblemsPage() {
  const { clearSession, logout } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [topics, setTopics] = useState<Topic[]>([]);
  const [topicsError, setTopicsError] = useState("");
  // problems stored here, the page renders each result from result.items
  const [result, setResult] = useState<PaginatedProblems | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeNotesProblemId, setActiveNotesProblemId] = useState<number | null>(null);
  const [noteDrafts, setNoteDrafts] = useState<Record<number, string>>({});
  const [updatingProgressProblemId, setUpdatingProgressProblemId] = useState<number | null>(null);
  const [progressError, setProgressError] = useState("");
  const [logoutError, setLogoutError] = useState("");
  const [loggingOut, setLoggingOut] = useState(false);

  async function handleLogout() {
    setLoggingOut(true);
    setLogoutError("");
    try {
      await logout();
    } catch {
      setLogoutError("Could not sign out. Please try again.");
    } finally {
      setLoggingOut(false);
    }
  }

  const handleNoteDraftChange = useCallback((problemId: number, draft: string) => {
    setNoteDrafts((current) => ({ ...current, [problemId]: draft }));
  }, []);

  const filters = useMemo(() => ({
    topic: searchParams.get("topic") ?? "",
    difficulty: searchParams.get("difficulty") ?? "",
    q: searchParams.get("q") ?? "",
    sortBy: searchParams.get("sort_by") === "difficulty" ? "difficulty" as const : "title" as const,
    sortOrder: searchParams.get("sort_order") === "desc" ? "desc" as const : "asc" as const,
    page: getPositiveInt(searchParams.get("page"), 1),
    pageSize: getPositiveInt(searchParams.get("page_size"), DEFAULT_PAGE_SIZE, 15),
  }), [searchParams]);

  const updateParams = useCallback((updates: Record<string, string | null>, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    for (const [key, value] of Object.entries(updates)) {
      if (value === null || value === "") next.delete(key);
      else next.set(key, value);
    }
    if (resetPage) next.delete("page");
    setActiveNotesProblemId(null);
    setSearchParams(next);
  }, [searchParams, setSearchParams]);

  useEffect(() => {
    const controller = new AbortController();
    async function loadTopics() {
      try {
        const response = await fetch(`${API_BASE_URL}/api/topics`, {
          credentials: "include",
          signal: controller.signal,
        });
        if (response.status === 401) {
          clearSession();
          return;
        }
        if (!response.ok) throw new Error("Could not load topics.");
        setTopics(await response.json() as Topic[]);
      } catch (cause) {
        if (!controller.signal.aborted) setTopicsError(cause instanceof Error ? cause.message : "Could not load topics.");
      }
    }
    void loadTopics();
    return () => controller.abort();
  }, [clearSession]);

  useEffect(() => {
    const controller = new AbortController();
    async function loadProblems() {
      setLoading(true);
      setError("");
      const params = new URLSearchParams({
        page: String(filters.page), page_size: String(filters.pageSize),
        sort_by: filters.sortBy, sort_order: filters.sortOrder,
      });
      if (filters.topic) params.set("topic", filters.topic);
      if (filters.difficulty) params.set("difficulty", filters.difficulty);
      if (filters.q) params.set("q", filters.q);
      try {
        const response = await fetch(`${API_BASE_URL}/api/problems?${params}`, {
          credentials: "include",
          signal: controller.signal,
        });
        if (response.status === 401) {
          clearSession();
          return;
        }
        if (!response.ok) throw new Error("Could not load problems. Please try again.");
        const data = await response.json() as PaginatedProblems;
        if (!controller.signal.aborted) {
          setResult(data);
          const lastPage = Math.max(1, Math.ceil(data.total / filters.pageSize));
          if (filters.page > lastPage) updateParams({ page: String(lastPage) }, false);
        }
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Could not load problems.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void loadProblems();
    return () => controller.abort();
  }, [clearSession, filters, updateParams]);

  async function toggleSolved(problem: Problem) {
    setProgressError("");
    setUpdatingProgressProblemId(problem.id);
    try {
      const response = await fetch(`${API_BASE_URL}/api/problems/${problem.id}/progress`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ is_solved: !problem.is_solved }),
      });

      if (response.status === 401) {
        clearSession();
        return;
      }
      if (!response.ok) throw new Error("Could not update solved status.");

      const progress = await response.json() as { is_solved: boolean };
      setResult((current) => current ? {
        ...current,
        items: current.items.map((item) => item.id === problem.id
          ? { ...item, is_solved: progress.is_solved }
          : item),
      } : current);
    } catch (cause) {
      setProgressError(cause instanceof Error ? cause.message : "Could not update solved status.");
    } finally {
      setUpdatingProgressProblemId(null);
    }
  }

  const totalPages = result ? Math.max(1, Math.ceil(result.total / filters.pageSize)) : 1;
  return (
    <main className={styles.page}>
      <header className={styles.pageHeader}>
        <button type="button" onClick={() => void handleLogout()} disabled={loggingOut}>
          {loggingOut ? "Signing out…" : "Sign out"}
        </button>
        {logoutError && <p className={styles.inlineError} role="alert">{logoutError}</p>}
        <p className={styles.eyebrow}>PRACTICE LIBRARY</p>
        <h1>Problems</h1>
        <p className={styles.intro}>Find your next problem and keep your practice moving.</p>
      </header>

      {topicsError && <p className={styles.inlineError} role="alert">{topicsError}</p>}
      <TopicBar topics={topics} selectedTopic={filters.topic} loading={loading} onSelectTopic={(topic) => updateParams({ topic })} />
      <ProblemToolBar
        key={filters.q}
        query={filters.q}
        difficulty={filters.difficulty as ProblemDifficulty | ""}
        sortBy={filters.sortBy as ProblemSortBy}
        sortOrder={filters.sortOrder as SortOrder}
        onQueryChange={(q) => updateParams({ q })}
        onDifficultyChange={(difficulty) => updateParams({ difficulty })}
        onSortChange={(sortBy, sortOrder) => updateParams({ sort_by: sortBy, sort_order: sortOrder })}
      />

      <section className={styles.results} aria-live="polite" aria-busy={loading}>
        {progressError && <p className={styles.inlineError} role="alert">{progressError}</p>}
        <div className={styles.resultsHeader}>
          <h2>{filters.topic || "All problems"}</h2>
          {result && <span>{result.total.toLocaleString()} problems</span>}
        </div>
        {error ? <div className={styles.stateMessage} role="alert">{error}</div> : loading ? (
          <div className={styles.stateMessage} role="status">Loading problems…</div>
        ) : result?.items.length ? (
          <ul className={styles.problemList}>
            {result.items.map((problem: Problem) => (
              <li key={problem.id} className={styles.problemRow}>
                <div className={styles.problemMain}>
                  <a 
                    className={styles.problemTitle} 
                    href={problem.external_url} 
                    target="_blank" rel="noreferrer"
                  >
                    {problem.title}
                  </a>
                  <button
                    type="button"
                    aria-expanded={activeNotesProblemId === problem.id}
                    aria-controls={`problem-notes-${problem.id}`}
                    onClick={() => setActiveNotesProblemId((current) => current === problem.id ? null : problem.id)}
                  >
                    {activeNotesProblemId === problem.id ? "Close notes" : "Notes"}
                  </button>
                  <div className={styles.topicTags} aria-label="Problem topics">
                    {problem.topics.map((topic) => (
                      <span key={topic.id} className={styles.tag}>{
                        topic.name}
                      </span>
                    ))}
                  </div>
                  {activeNotesProblemId === problem.id && (
                    <div id={`problem-notes-${problem.id}`}>
                      <ProblemNotes
                        key={problem.id}
                        problemId={problem.id}
                        draft={noteDrafts[problem.id]}
                        onDraftChange={handleNoteDraftChange}
                      />
                    </div>
                  )}

                </div>

                <div className={styles.problemMeta}>
                  <span className={`${styles.difficulty} ${styles[problem.difficulty.toLowerCase()]}`}>{problem.difficulty}</span>
                  <button
                    type="button"
                    aria-pressed={problem.is_solved}
                    disabled={updatingProgressProblemId !== null}
                    className={problem.is_solved ? styles.solved : styles.unsolved}
                    onClick={() => void toggleSolved(problem)}
                  >
                    {updatingProgressProblemId === problem.id
                      ? "Updating…"
                      : problem.is_solved ? "Solved" : "Mark solved"}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        ) : <div className={styles.stateMessage}>No problems match these filters. Try changing your search.</div>}
      </section>

      {result && result.total > 0 && <nav className={styles.pagination} aria-label="Problem pages">
        <span>Page {Math.min(filters.page, totalPages)} of {totalPages}</span>
        <div className={styles.pageButtons}>
          <button type="button" disabled={loading || filters.page <= 1} onClick={() => updateParams({ page: String(filters.page - 1) }, false)}>Previous</button>
          <button type="button" disabled={loading || filters.page >= totalPages} onClick={() => updateParams({ page: String(filters.page + 1) }, false)}>Next</button>
        </div>
      </nav>}
    </main>
  );
}
