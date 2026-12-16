import { useEffect, useRef, useState, type SubmitEvent } from "react";
import { useNavigate } from "react-router-dom";

// Use the configured API host when provided; default to the local FastAPI server.
const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// Shape of a saved note returned by the GET, POST, and PUT endpoints.
// The GET endpoint itself can also return null when this user has no note yet.
interface NoteResponse {
  id: number;
  content: string | null;
  created_at: string;
  updated_at: string;
}

// The parent passes the ID of the problem whose row opened this editor.
interface ProblemNotesProps {
  problemId: number;
  draft: string | undefined;
  onDraftChange: (problemId: number, draft: string) => void;
}

// Prefer the backend's error detail when available, with a readable fallback
// for responses that don't contain a JSON detail field.
async function getErrorDetail(response: Response, fallback: string) {
  const data = await response.json().catch(() => null) as { detail?: unknown } | null;
  if (typeof data?.detail === "string") return data.detail;
  if (response.status === 401) return "Please sign in to manage notes.";
  return fallback;
}

// Editor for the current user's note attached to one problem.
export function ProblemNotes({ problemId, draft, onDraftChange }: ProblemNotesProps) {
  const navigate = useNavigate();
  // Saved note is null when GET reports that no note exists yet.
  const [note, setNote] = useState<NoteResponse | null>(null);
  // Remember whether the parent already has unsaved text for this problem.
  const hasParentDraft = useRef(draft !== undefined);
  // Controls the initial GET request and its loading message.
  const [loading, setLoading] = useState(true);
  // A load failure prevents editing because we don't know whether a note exists.
  const [loadError, setLoadError] = useState("");
  // Errors from saving or deleting are shown beside the editor.
  const [error, setError] = useState("");
  // Short confirmation shown after a successful save or delete.
  const [statusMessage, setStatusMessage] = useState("");
  // These flags disable controls and provide action-specific button labels.
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  // Load this user's note whenever this editor is mounted for a problem.
  useEffect(() => {
    // If the editor closes or the problem changes, cancel the pending GET
    // and avoid applying an old problem's result to the UI.
    const controller = new AbortController();

    async function loadNote() {
      try {
        // The cookie identifies the user; problemId identifies the requested note.
        const response = await fetch(`${API_URL}/api/problems/${problemId}/notes`, {
          credentials: "include",
          signal: controller.signal,
        });

        if (response.status === 401) {
          navigate("/login", { replace: true });
          throw new Error("Your session expired. Please sign in again.");
        }
        if (!response.ok) {
          throw new Error(await getErrorDetail(response, "Could not load this note."));
        }

        // A successful GET returns either a NoteResponse or JSON null.
        const data = await response.json() as NoteResponse | null;
        if (!controller.signal.aborted) {
        // Keep the saved record, and initialize the parent draft only on first open.
          setNote(data);
          if (!hasParentDraft.current) {
            onDraftChange(problemId, data?.content ?? "");
            hasParentDraft.current = true;
          }
        }
      } catch (cause) {
        // Ignore aborts; display other network or API failures.
        if (!controller.signal.aborted) {
          setLoadError(cause instanceof Error ? cause.message : "Could not load this note.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    // Start the request without making the effect itself asynchronous.
    void loadNote();
    return () => controller.abort();
  }, [problemId, onDraftChange, navigate]);

  // Create a note when none is saved; otherwise update the existing note.
  async function saveNote(event: SubmitEvent<HTMLFormElement>) {
    // Keep the browser from navigating/reloading when the form is submitted.
    event.preventDefault();
    // Clear feedback from the previous save attempt.
    setError("");
    setStatusMessage("");

    // Whitespace-only text is not useful as a note; deletion has its own action.
    const noteText = draft ?? "";
    if (!noteText.trim()) {
      setError("Enter some note text before saving. Delete the note if you want to remove it.");
      return;
    }

    setSaving(true);
    try {
      // The route and payload are shared by POST (create) and PUT (update).
      const response = await fetch(`${API_URL}/api/problems/${problemId}/notes`, {
        method: note ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ content: noteText }),
      });

      if (response.status === 401) {
        navigate("/login", { replace: true });
        throw new Error("Your session expired. Please sign in again.");
      }
      if (!response.ok) {
        throw new Error(await getErrorDetail(response, "Could not save this note."));
      }

      // Store the server's saved representation, including its generated ID/timestamps.
      const savedNote = await response.json() as NoteResponse;
      setNote(savedNote);
      onDraftChange(problemId, savedNote.content ?? "");
      setStatusMessage("Note saved.");
    } catch (cause) {
      // Keep the draft intact so the user can retry after an error.
      setError(cause instanceof Error ? cause.message : "Could not save this note.");
    } finally {
      // Re-enable the editor whether the request succeeded or failed.
      setSaving(false);
    }
  }

  // Delete the saved note for this problem and signed-in user.
  async function deleteNote() {
    // There is nothing to delete when GET returned null or the note was removed.
    if (!note) return;
    setError("");
    setStatusMessage("");
    setDeleting(true);

    try {
      // DELETE succeeds with a 204 response, so there is no response body to parse.
      const response = await fetch(`${API_URL}/api/problems/${problemId}/notes`, {
        method: "DELETE",
        credentials: "include",
      });

      if (response.status === 401) {
        navigate("/login", { replace: true });
        throw new Error("Your session expired. Please sign in again.");
      }
      if (!response.ok) {
        throw new Error(await getErrorDetail(response, "Could not delete this note."));
      }

      // Clear the saved-note state and textarea after the server confirms deletion.
      setNote(null);
      onDraftChange(problemId, "");
      setStatusMessage("Note deleted.");
    } catch (cause) {
      // Leave the note and draft visible so the user can retry.
      setError(cause instanceof Error ? cause.message : "Could not delete this note.");
    } finally {
      // Re-enable controls after the delete request finishes.
      setDeleting(false);
    }
  }

  // Treat any active request as busy so the user can't submit conflicting actions.
  const busy = loading || saving || deleting;

  return (
    <section aria-label="Problem notes" style={{ marginTop: "0.9rem", width: "min(100%, 40rem)" }}>
      {/* Show the load state first; don't show an editable blank note after a failed GET. */}
      {loading ? <p role="status">Loading note…</p> : loadError ? (
        <p role="alert" style={{ color: "#ff9e9e" }}>{loadError}</p>
      ) : (
        <form onSubmit={saveNote}>
          {/* Associate the visible label with this problem's textarea. */}
          <label htmlFor={`problem-note-${problemId}`} style={{ display: "block", marginBottom: "0.45rem", color: "#dfe8f4" }}>
            Your note
          </label>
          {/* Controlled input: draft state drives the value and locks during requests. */}
          <textarea
            id={`problem-note-${problemId}`}
            value={draft ?? ""}
            onChange={(event) => onDraftChange(problemId, event.target.value)}
            disabled={busy}
            rows={5}
            placeholder="Write your approach, hints, or things to review…"
            style={{ boxSizing: "border-box", width: "100%", resize: "vertical", padding: "0.75rem", border: "1px solid #2a384c", borderRadius: "8px", background: "#111c2a", color: "#e6edf7", font: "inherit" }}
          />
          {/* Use alert for errors so assistive technology announces them. */}
          {error && <p role="alert" style={{ color: "#ff9e9e" }}>{error}</p>}
          {/* Use status for successful actions without interrupting the user. */}
          {statusMessage && <p role="status" style={{ color: "#62d7ad" }}>{statusMessage}</p>}
          <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.6rem" }}>
            {/* Button text reflects whether this creates or updates the saved note. */}
            <button type="submit" disabled={busy}>{saving ? "Saving…" : note ? "Save changes" : "Save note"}</button>
            {/* Only saved notes can be deleted. */}
            {note && <button type="button" disabled={busy} onClick={() => void deleteNote()}>{deleting ? "Deleting…" : "Delete note"}</button>}
          </div>
        </form>
      )}
    </section>
  );
}
