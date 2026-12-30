import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { StatCard } from "../../components/dashboard/StatCard";
import { DifficultyChart } from "../../components/dashboard/DifficultyChart";
import { TopicProgress } from "../../components/dashboard/TopicProgress";
import { RecentSolves } from "../../components/dashboard/RecentSolves";
import { CommunityRankings } from "../../components/dashboard/CommunityRankings";
import { ActivityChart } from "../../components/dashboard/ActivityChart";
import type { CommunityDashboard, PersonalDashboard } from "../../types/dashboard";
import styles from "../../components/dashboard/dashboard.module.css";

export default function Dashboard() {
  const { request, user } = useAuth();
  const [personal, setPersonal] = useState<PersonalDashboard | null>(null);
  const [community, setCommunity] = useState<CommunityDashboard | null>(null);
  const [personalError, setPersonalError] = useState("");
  const [communityError, setCommunityError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    async function loadPersonal() {
    }
    async function loadCommunity() {
      try {
        const data = await request<PersonalDashboard>("/api/dashboard/me", { signal: controller.signal });
        if (!controller.signal.aborted) setPersonal(data);
      } catch {
        if (!controller.signal.aborted) setPersonalError("Could not load your progress.");
      }
      try {
        const data = await request<CommunityDashboard>("/api/dashboard/community", { signal: controller.signal });
        if (!controller.signal.aborted) setCommunity(data);
      } catch {
        if (!controller.signal.aborted) setCommunityError("Could not load community statistics.");
      }
    }
    void loadPersonal();
    void loadCommunity();
    return () => controller.abort();
  }, [request, attempt]);

  function retry() {
    setPersonalError("");
    setCommunityError("");
    setAttempt((value) => value + 1);
  }

  return (
    <main className={styles.page}>
      <header className={styles.pageHeader}>
        <p className={styles.eyebrow}>PRACTICE OVERVIEW</p>
        <h1>Dashboard</h1>
        <p>Your progress and community activity at a glance.</p>
        {user && <p className={styles.accountLabel}>Signed in as {user.email}</p>}
      </header>
      <section aria-labelledby="personal-heading" className={styles.section}>
        <div className={styles.sectionHeading}>
          <h2 id="personal-heading">Your progress</h2>
          <Link to="/problems">Browse problems →</Link>
        </div>
        {personalError ? <p role="alert">{personalError} <button type="button" onClick={retry}>Retry</button></p>
          : !personal ? <p role="status">Loading your progress…</p> : <>
            <div className={styles.stats}>
              <StatCard label="Problems solved" value={personal.total_solved} />
              <StatCard label="Easy" value={personal.by_difficulty.Easy} />
              <StatCard label="Medium" value={personal.by_difficulty.Medium} />
              <StatCard label="Hard" value={personal.by_difficulty.Hard} />
            </div>
            <div className={styles.twoColumns}>
              <section className={styles.panel}><h3>Difficulty breakdown</h3><DifficultyChart counts={personal.by_difficulty} /></section>
              <section className={styles.panel}><h3>Your top topics</h3><TopicProgress topics={personal.by_topic} /></section>
            </div>
            <div className={styles.twoColumns}>
              <section className={styles.panel}><h3>Practice activity</h3><ActivityChart activity={personal.activity} /></section>
              <section className={styles.panel}><h3>Recent solves</h3><RecentSolves solves={personal.recent_solves} /></section>
            </div>
          </>}
      </section>
      <section aria-labelledby="community-heading" className={styles.section}>
        <div className={styles.sectionHeading}><h2 id="community-heading">Community</h2></div>
        {communityError ? <p role="alert">{communityError} <button type="button" onClick={retry}>Retry</button></p>
          : !community ? <p role="status">Loading community statistics…</p> : <>
            <div className={styles.stats}>
              <StatCard label="Members" value={community.total_users} />
              <StatCard label="Total solves" value={community.total_solves} />
              <StatCard label="Unique problems solved" value={community.unique_problems_solved} />
            </div>
            <CommunityRankings data={community} />
          </>}
      </section>
    </main>
  );
}
