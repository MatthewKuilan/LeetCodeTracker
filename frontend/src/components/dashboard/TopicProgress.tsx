import type { TopicCount } from "../../types/dashboard";
import styles from "./dashboard.module.css";

export function TopicProgress({ topics }: { topics: TopicCount[] }) {
  const max = Math.max(1, ...topics.map((topic) => topic.solved));
  if (!topics.length) return <p className={styles.detail}>No solved topics yet.</p>;
  return (
    <ul className={styles.topicList}>
      {topics.map((topic) => (
        <li key={topic.name}>
          <div className={styles.barLabel}><span>{topic.name}</span><strong>{topic.solved.toLocaleString()}</strong></div>
          <div className={styles.barTrack} aria-hidden="true">
            <div className={styles.barFill} style={{ width: `${topic.solved / max * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}
