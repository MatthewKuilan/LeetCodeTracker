import { useState } from "react";
import type { PersonalDashboard } from "../../types/dashboard";
import styles from "./dashboard.module.css";

const DAY = 86_400_000;
const key = (date: Date) => date.toISOString().slice(0, 10);
const label = (date: Date, monthOnly = false) => new Intl.DateTimeFormat("en", {
  timeZone: "UTC", month: "short", ...(monthOnly ? { year: "2-digit" } : { day: "numeric" }),
}).format(date);

export function ActivityChart({ activity }: { activity: PersonalDashboard["activity"] }) {
  const [period, setPeriod] = useState<"week" | "month">("week");
  const today = new Date(`${key(new Date())}T00:00:00Z`);
  const counts = new Map(activity.map(({ day, solves }) => [day, solves]));
  const days = Array.from({ length: 84 }, (_, index) => new Date(today.getTime() - (83 - index) * DAY));
  const monday = new Date(today.getTime() - ((today.getUTCDay() + 6) % 7) * DAY);
  const buckets = Array.from({ length: 12 }, (_, index) => {
    const start = period === "week"
      ? new Date(monday.getTime() - (11 - index) * 7 * DAY)
      : new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - (11 - index), 1));
    const end = period === "week"
      ? new Date(start.getTime() + 7 * DAY)
      : new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 1));
    const value = activity.reduce((sum, item) =>
      item.day >= key(start) && item.day < key(end) ? sum + item.solves : sum, 0);
    return { start, value };
  });
  const max = Math.max(1, ...buckets.map((bucket) => bucket.value));
  const heatMax = Math.max(1, ...days.map((day) => counts.get(key(day)) ?? 0));
  return (
    <>
      <div className={styles.heatmap} role="img" aria-label="Solve activity over the last 84 days">
        {days.map((day) => {
          const value = counts.get(key(day)) ?? 0;
          return <span key={key(day)} title={`${key(day)}: ${value} solve actions`}
            className={styles.heatCell} style={{ background: value ? `rgba(66, 184, 160, ${0.35 + 0.65 * value / heatMax})` : "#27374a" }} />;
        })}
      </div>
      <div className={styles.chartHeader}>
        <p className={styles.detail}>Last 84 days · UTC</p>
        <div className={styles.periodButtons} aria-label="Activity period">
          <button type="button" className="app-action-button" aria-pressed={period === "week"} onClick={() => setPeriod("week")}>Weekly</button>
          <button type="button" className="app-action-button" aria-pressed={period === "month"} onClick={() => setPeriod("month")}>Monthly</button>
        </div>
      </div>
      <ul className={styles.activityBars} aria-label={`${period === "week" ? "Weekly" : "Monthly"} solve actions`}>
        {buckets.map(({ start, value }) => (
          <li key={key(start)}>
            <strong>{value}</strong>
            <div className={styles.activityTrack} aria-hidden="true">
              <div style={{ height: `${value / max * 100}%` }} />
            </div>
            <span>{label(start, period === "month")}</span>
          </li>
        ))}
      </ul>
      <p className={styles.detail}>Counts solve actions recorded since activity tracking began. Solving again after unmarking counts again.</p>
      <details className={styles.activityDetails}>
        <summary>Daily activity details</summary>
        {activity.length ? <ul>{activity.map(({ day, solves }) => <li key={day}>{day} · {solves} solve actions</li>)}</ul>
          : <p>No solve actions recorded yet.</p>}
      </details>
    </>
  );
}
