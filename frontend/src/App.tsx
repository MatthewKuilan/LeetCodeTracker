import { useEffect, useState, type FormEvent } from "react";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

type Problem = {
  id: number;
  title: string;
  difficulty: string;
  solved: boolean;
};

function App() {
  const [problems, setProblems] = useState<Problem[]>([]);
  const [title, setTitle] = useState("");
  const [difficulty, setDifficulty] = useState("Medium");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function loadProblems() {
    try {
      const response = await fetch(`${API_URL}/api/problems`);

      if (!response.ok) {
        throw new Error("Could not load problems");
      }

      setProblems(await response.json());
      setError("");
    } catch {
      setError("Could not connect to the backend.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadProblems();
  }, []);

  async function addProblem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    try {
      const response = await fetch(`${API_URL}/api/problems`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, difficulty }),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail ?? "Could not add problem");
      }

      const problem: Problem = await response.json();
      setProblems((current) => [...current, problem]);
      setTitle("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    }
  }

  return (
    <main>
      <h1>LeetCode Tracker</h1>
      <p>Track the coding problems you are practicing.</p>

      <form onSubmit={addProblem}>
        <input
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="Problem title"
          required
        />

        <select
          value={difficulty}
          onChange={(event) => setDifficulty(event.target.value)}
        >
          <option>Easy</option>
          <option>Medium</option>
          <option>Hard</option>
        </select>

        <button type="submit">Add problem</button>
      </form>

      {error && <p role="alert">{error}</p>}
      {loading ? (
        <p>Loading problems...</p>
      ) : (
        <ul>
          {problems.map((problem) => (
            <li key={problem.id}>
              {problem.title} — {problem.difficulty}
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}

export default App;