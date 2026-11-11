import type { KeyboardEvent } from "react";
import type { Topic } from "../types/problem";
import styles from "./TopicBar.module.css";

interface TopicBarProps {
  topics: Topic[];
  selectedTopic: string;
  onSelectTopic: (topic: string) => void;
  loading?: boolean;
}

export function TopicBar({ topics, selectedTopic, onSelectTopic, loading = false }: TopicBarProps) {
  const choices = ["", ...topics.map((topic) => topic.name)];
  const selectedIndex = Math.max(0, choices.indexOf(selectedTopic));

  function handleKeyDown(event: KeyboardEvent<HTMLElement>) {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const direction = event.key === "ArrowRight" ? 1 : -1;
    const nextIndex = (selectedIndex + direction + choices.length) % choices.length;
    onSelectTopic(choices[nextIndex]);
    event.currentTarget.querySelectorAll<HTMLButtonElement>("button")[nextIndex]?.focus();
  }

  return (
    <nav className={styles.topicBar} aria-label="Filter problems by topic" onKeyDown={handleKeyDown}>
      <div className={styles.topicTrack}>
        <button type="button" tabIndex={selectedIndex === 0 ? 0 : -1} className={`${styles.topicChip} ${selectedTopic === "" ? styles.active : ""}`} aria-pressed={selectedTopic === ""} onClick={() => onSelectTopic("")}>
          All topics
        </button>
        {topics.map((topic, index) => (
          <button
            key={topic.id}
            type="button"
            className={`${styles.topicChip} ${selectedTopic === topic.name ? styles.active : ""}`}
            aria-pressed={selectedTopic === topic.name}
            disabled={loading}
            tabIndex={selectedIndex === index + 1 ? 0 : -1}
            onClick={() => onSelectTopic(topic.name)}
          >
            {topic.name}
          </button>
        ))}
      </div>
    </nav>
  );
}
