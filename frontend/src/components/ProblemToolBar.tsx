import { useEffect, useState, type SubmitEvent } from "react";
import type { ProblemDifficulty, ProblemSortBy, SortOrder } from "../types/problem";
import styles from "./ProblemToolBar.module.css";

const SEARCH_DEBOUNCE_MS = 500;

interface ProblemToolBarProps {
  query: string;
  difficulty: ProblemDifficulty | "";
  sortBy: ProblemSortBy;
  sortOrder: SortOrder;
  onQueryChange: (query: string) => void;
  onDifficultyChange: (difficulty: ProblemDifficulty | "") => void;
  onSortChange: (sortBy: ProblemSortBy, sortOrder: SortOrder) => void;
}

export function ProblemToolBar({ query, difficulty, sortBy, sortOrder, onQueryChange, onDifficultyChange, onSortChange }: ProblemToolBarProps) {
  const [draftQuery, setDraftQuery] = useState(query);

  useEffect(() => {
    // Restore the input when navigating through browser history.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setDraftQuery(query);
  }, [query]);

  useEffect(() => {
    const nextQuery = draftQuery.trim();
    if (nextQuery === query) return;
    const timer = window.setTimeout(() => onQueryChange(nextQuery), SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [draftQuery, query, onQueryChange]);

  function submitSearch(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (draftQuery.trim() !== query) onQueryChange(draftQuery.trim());
  }

  return (
    <form className={styles.toolbar} onSubmit={submitSearch} role="search">
      <label className={styles.searchLabel}>
        <span className={styles.srOnly}>Search problems</span>
        <input type="search" value={draftQuery} maxLength={100} placeholder="Search titles or topics" onChange={(event) => setDraftQuery(event.target.value)} />
      </label>
      <label className={styles.controlLabel}>
        <span>Difficulty</span>
        <select value={difficulty} onChange={(event) => onDifficultyChange(event.target.value as ProblemDifficulty | "")}>
          <option value="">All difficulties</option>
          <option value="Easy">Easy</option>
          <option value="Medium">Medium</option>
          <option value="Hard">Hard</option>
        </select>
      </label>
      <label className={styles.controlLabel}>
        <span>Sort by</span>
        <select value={`${sortBy}:${sortOrder}`} onChange={(event) => {
          const [nextSort, nextOrder] = event.target.value.split(":") as [ProblemSortBy, SortOrder];
          onSortChange(nextSort, nextOrder);
        }}>
          <option value="title:asc">Title A–Z</option>
          <option value="title:desc">Title Z–A</option>
          <option value="difficulty:asc">Difficulty ascending</option>
          <option value="difficulty:desc">Difficulty descending</option>
        </select>
      </label>
      <button className={`${styles.searchButton} app-action-button`} type="submit">Search</button>
    </form>
  );
}
