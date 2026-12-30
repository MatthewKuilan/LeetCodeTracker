import styles from "./dashboard.module.css";

export function StatCard({ label, value, detail }: { label: string; value: number; detail?: string }) {
  return (
    <div className={styles.statCard}>
      <span className={styles.statLabel}>{label}</span>
      <strong className={styles.statValue}>{value.toLocaleString()}</strong>
      {detail && <span className={styles.detail}>{detail}</span>}
    </div>
  );
}
