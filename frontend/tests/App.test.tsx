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
