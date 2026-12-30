import type { PersonalDashboard } from "../../types/dashboard";
import styles from "./dashboard.module.css";

const levels = [
  { name: "Easy", color: "#57d4a0" },
  { name: "Medium", color: "#edba61" },
  { name: "Hard", color: "#f07884" },
] as const;

export function DifficultyChart({ counts }: { counts: PersonalDashboard["by_difficulty"] }) {
  const total = counts.Easy + counts.Medium + counts.Hard;
  const easy = total ? counts.Easy / total * 100 : 0;
  const medium = total ? easy + counts.Medium / total * 100 : 0;
  const background = total
    ? `conic-gradient(#57d4a0 0% ${easy}%, #edba61 ${easy}% ${medium}%, #f07884 ${medium}% 100%)`
    : "#27374a";
  return (
    <div className={styles.difficultyChart}>
      <div className={styles.donut} style={{ background }} role="img"
        aria-label={levels.map(({ name }) => `${name}: ${counts[name]}`).join(", ")}>
        <span>{total.toLocaleString()}</span>
      </div>
      <ul className={styles.legend}>
        {levels.map(({ name, color }) => (
          <li key={name}><i style={{ background: color }} aria-hidden="true" />{name}<strong>{counts[name]}</strong></li>
        ))}
      </ul>
    </div>
  );
}
