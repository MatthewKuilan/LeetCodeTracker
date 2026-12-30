import { Link } from "react-router-dom";
import type { PersonalDashboard } from "../../types/dashboard";
import styles from "./dashboard.module.css";

export function RecentSolves({ solves }: { solves: PersonalDashboard["recent_solves"] }) {
  if (!solves.length) return <p className={styles.detail}>Mark a problem solved to see it here.</p>;
  return (
    <ul className={styles.ranking}>
      {solves.map((solve) => (
        <li key={solve.problem_id}>
          <Link to={`/problems?${new URLSearchParams({ q: solve.title })}`}>{solve.title}</Link>
          <time dateTime={solve.solved_at}>{solve.solved_at.slice(0, 10)}</time>
        </li>
      ))}
    </ul>
  );
}
