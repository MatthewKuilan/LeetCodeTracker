import { Link } from "react-router-dom";
import type { CommunityDashboard } from "../../types/dashboard";
import { TopicProgress } from "./TopicProgress";
import styles from "./dashboard.module.css";

export function CommunityRankings({ data }: { data: CommunityDashboard }) {
  return (
    <div className={styles.twoColumns}>
      <section className={styles.panel}>
        <h3>Most solved problems</h3>
        {data.popular_problems.length ? (
          <ol className={styles.ranking}>
            {data.popular_problems.map((problem, index) => (
              <li key={problem.problem_id}>
                <span className={styles.rankNumber}>{index + 1}.</span>
                <Link to={`/problems?${new URLSearchParams({ q: problem.title })}`}>{problem.title}</Link>
                <span>{problem.solvers} {problem.solvers === 1 ? "solver" : "solvers"}</span>
              </li>
            ))}
          </ol>
        ) : <p className={styles.detail}>No community solves yet.</p>}
      </section>
      <section className={styles.panel}>
        <h3>Most practiced topics</h3>
        <TopicProgress topics={data.popular_topics} />
      </section>
    </div>
  );
}
