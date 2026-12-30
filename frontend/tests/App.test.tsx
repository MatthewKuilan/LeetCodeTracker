import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";

const user = { id: 1, email: "alice@example.com", created_at: "2026-01-01T00:00:00Z" };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("session handling", () => {
  it("returns to login when a protected request reports an expired session", async () => {
    window.history.replaceState({}, "", "/problems");
    vi.stubGlobal("fetch", vi.fn(async (input: string) => {
      if (input === "/api/me") return json(user);
      return json({ detail: "Invalid authentication credentials" }, 401);
    }));

    render(<App />);
    expect(await screen.findByRole("heading", { name: "Welcome Back" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/login");
  });

  it("shows invalid login credentials without treating them as an expired session", async () => {
    const fetchMock = vi.fn(async (input: string) => {
      if (input === "/api/me") return json({ detail: "Missing authentication credentials" }, 401);
      return json({ detail: "Invalid email or password" }, 401);
    });
    vi.stubGlobal("fetch", fetchMock);
    const actor = userEvent.setup();
    render(<App />);

    await actor.type(await screen.findByPlaceholderText("you@example.com"), "alice@example.com");
    await actor.type(screen.getByPlaceholderText("*********"), "incorrect");
    await actor.click(screen.getByRole("button", { name: "Log In" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
    expect(window.location.pathname).toBe("/login");
  });

  it("signs out after the server clears the cookie", async () => {
    let signedIn = true;
    vi.stubGlobal("fetch", vi.fn(async (input: string) => {
      if (input === "/api/me") return json(user);
      if (input === "/api/logout") {
        signedIn = false;
        return json({ message: "Logged out" });
      }
      if (input === "/api/topics") return json([]);
      if (input.startsWith("/api/problems?")) return json({ items: [], total: 0, page: 1, page_size: 15 });
      throw new Error("Unexpected request");
    }));
    window.history.replaceState({}, "", "/problems");
    const actor = userEvent.setup();
    render(<App />);
    await actor.click(await screen.findByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(signedIn).toBe(false));
    expect(await screen.findByRole("heading", { name: "Welcome Back" })).toBeInTheDocument();
  });

  it("saves a note and updates solved status", async () => {
    const problem = {
      id: 7,
      title: "Two Sum",
      difficulty: "Easy",
      is_solved: false,
      external_url: "https://leetcode.com/problems/two-sum/",
      topics: [],
    };
    vi.stubGlobal("fetch", vi.fn(async (input: string, options?: RequestInit) => {
      if (input === "/api/me") return json(user);
      if (input === "/api/topics") return json([]);
      if (input.startsWith("/api/problems?")) return json({ items: [problem], total: 1, page: 1, page_size: 15 });
      if (input === "/api/problems/7/progress") return json({ is_solved: true });
      if (input === "/api/problems/7/notes" && options?.method === "POST") {
        return json({ id: 1, content: "Use a map", created_at: "", updated_at: "" }, 201);
      }
      if (input === "/api/problems/7/notes") return json(null);
      throw new Error("Unexpected request");
    }));
    window.history.replaceState({}, "", "/problems");
    const actor = userEvent.setup();
    render(<App />);

    await actor.click(await screen.findByRole("button", { name: "Notes" }));
    await actor.type(await screen.findByLabelText("Your note"), "Use a map");
    await actor.click(screen.getByRole("button", { name: "Save note" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Note saved");
    await actor.click(screen.getByRole("button", { name: "Mark solved" }));
    expect(await screen.findByRole("button", { name: "Solved" })).toHaveAttribute("aria-pressed", "true");
  });
});

describe("catalog filters", () => {
  it("finds topics and searches without submitting the form", async () => {
    const fetchMock = vi.fn(async (input: string) => {
      if (input === "/api/me") return json(user);
      if (input === "/api/topics") return json([{ id: 1, name: "Graph" }, { id: 2, name: "Array" }]);
      if (input.startsWith("/api/problems?")) return json({ items: [], total: 0, page: 1, page_size: 15 });
      throw new Error("Unexpected request");
    });
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/problems");
    const actor = userEvent.setup();
    render(<App />);

    await actor.click(await screen.findByRole("button", { name: /Topic All topics/ }));
    await actor.type(screen.getByLabelText("Find a topic"), "graph");
    await actor.click(await screen.findByRole("button", { name: "Graph" }));
    expect(screen.getByRole("button", { name: /Topic Graph/ })).toBeInTheDocument();
    await actor.type(screen.getByRole("searchbox", { name: "Search problems" }), "path");
    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) =>
      url.startsWith("/api/problems?") && new URLSearchParams(url.split("?")[1]).get("q") === "path"
      && new URLSearchParams(url.split("?")[1]).get("topic") === "Graph"
    )).toBe(true));
    await actor.click(await screen.findByRole("button", { name: "Clear filters" }));
    expect(await screen.findByRole("button", { name: /Topic All topics/ })).toBeInTheDocument();
    expect(screen.getByRole("searchbox", { name: "Search problems" })).toHaveValue("");
  });
});

describe("dashboard", () => {
  it("renders personal and community summaries and switches activity periods", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: string) => {
      if (input === "/api/me") return json(user);
      if (input === "/api/dashboard/me") return json({
        total_solved: 3,
        by_difficulty: { Easy: 1, Medium: 2, Hard: 0 },
        by_topic: [{ name: "Array", solved: 3 }],
        recent_solves: [{ problem_id: 7, title: "Two Sum", solved_at: "2026-01-01T00:00:00Z" }],
        activity: [],
      });
      if (input === "/api/dashboard/community") return json({
        total_users: 2, total_solves: 4, unique_problems_solved: 3,
        popular_problems: [{ problem_id: 7, title: "Two Sum", solvers: 2 }],
        popular_topics: [{ name: "Array", solved: 4 }],
      });
      throw new Error("Unexpected request");
    }));
    window.history.replaceState({}, "", "/dashboard");
    const actor = userEvent.setup();
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Your progress" })).toBeInTheDocument();
    expect(await screen.findByText("Problems solved")).toBeInTheDocument();
    expect(await screen.findByText("Unique problems solved")).toBeInTheDocument();
    await actor.click(screen.getByRole("button", { name: "Monthly" }));
    expect(screen.getByRole("button", { name: "Monthly" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("link", { name: "Problems" })).toHaveAttribute("href", "/problems");
  });
});
