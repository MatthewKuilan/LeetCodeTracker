import { useState } from "react";
import type { Topic } from "../types/problem";
import styles from "./TopicBar.module.css";

interface TopicBarProps {
  topics: Topic[];
  selectedTopic: string;
  onSelectTopic: (topic: string) => void;
  loading?: boolean;
}

export function TopicBar({ topics, selectedTopic, onSelectTopic, loading = false }: TopicBarProps) {
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState("");
  const matches = topics.filter((topic) => topic.name.toLowerCase().includes(filter.trim().toLowerCase()));

  function selectTopic(topic: string) {
    onSelectTopic(topic);
    setOpen(false);
    setFilter("");
  }

  return (
    <nav className={styles.topicBar} aria-label="Filter problems by topic">
      <button
        type="button"
        className={styles.topicToggle}
        aria-expanded={open}
        aria-controls="topic-options"
        onClick={() => { setOpen(!open); setFilter(""); }}
      >
        <span>Topic</span> <strong>{selectedTopic || "All topics"}</strong>
        <span aria-hidden="true">{open ? "▴" : "▾"}</span>
      </button>
      {selectedTopic && (
        <button type="button" className={styles.clearTopic} onClick={() => selectTopic("")}>
          Clear topic
        </button>
      )}
      <div id="topic-options" className={styles.options} hidden={!open}>
        <label className={styles.filterLabel}>
          Find a topic
          <input type="search" value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="Filter topics…" />
        </label>
        <div className={styles.topicTrack}>
          <button type="button" className={`${styles.topicChip} ${!selectedTopic ? styles.active : ""}`}
            aria-pressed={!selectedTopic} onClick={() => selectTopic("")}>
            All topics
          </button>
          {matches.map((topic) => (
            <button key={topic.id} type="button" disabled={loading}
              className={`${styles.topicChip} ${selectedTopic === topic.name ? styles.active : ""}`}
              aria-pressed={selectedTopic === topic.name} onClick={() => selectTopic(topic.name)}>
              {topic.name}
            </button>
          ))}
        </div>
        {matches.length === 0 && <p className={styles.empty}>No topics match your filter.</p>}
      </div>
    </nav>
  );
}
