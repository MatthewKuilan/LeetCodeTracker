import { useState } from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import styles from "./AppNavigation.module.css";

export function AppNavigation() {
  const { logout } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function signOut() {
    setBusy(true);
    setError("");
    try {
      await logout();
    } catch {
      setError("Could not sign out. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <span className={styles.brand}>LeetCode Tracker</span>
        <nav aria-label="Main navigation" className={styles.nav}>
          <NavLink to="/dashboard">Dashboard</NavLink>
          <NavLink to="/problems">Problems</NavLink>
        </nav>
        <button type="button" className="app-action-button" disabled={busy} onClick={() => void signOut()}>
          {busy ? "Signing out…" : "Sign out"}
        </button>
      </div>
      {error && <p className={styles.error} role="alert">{error}</p>}
    </header>
  );
}
