import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { AiSuggestion } from "../api/types";
import { AiSuggestionCard } from "../components/AiSuggestionCard";
import { mockApi } from "./mockApi";

const SUGGESTION: AiSuggestion = {
  id: 7,
  finding_id: 1,
  provider: "mock",
  model: "mock-heuristic-1",
  suggested_status: "accepted",
  likely_false_positive: false,
  confidence: "high",
  rationale: "QA-002 failed: measured height=0.",
  evidence_refs: ["frame:9/object:cone-02"],
  latency_ms: 3,
  input_tokens: null,
  output_tokens: null,
  decision: "pending",
  decided_by: null,
  created_at: "2026-12-13T00:00:00Z",
};

function backend(enabled: boolean, existing: AiSuggestion[]) {
  let list = existing;
  return mockApi(({ method, url, body }) => {
    if (url.endsWith("/ai/status")) return { json: { enabled, provider: enabled ? "mock" : "off", model: null } };
    if (url.endsWith("/ai-suggestions") && method === "GET") return { json: list };
    if (url.endsWith("/ai-suggestion") && method === "POST") {
      list = [SUGGESTION];
      return { status: 201, json: SUGGESTION };
    }
    if (url.endsWith("/decision")) {
      const decided = { ...SUGGESTION, decision: (body as { accept: boolean }).accept ? "accepted" : "dismissed" };
      list = [decided as AiSuggestion];
      return { json: decided };
    }
    return undefined;
  });
}

describe("AiSuggestionCard", () => {
  it("renders nothing when AI assist is off", async () => {
    const calls = backend(false, []);
    const { container } = render(<AiSuggestionCard findingId={1} canAct onApplied={() => {}} />);
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/ai/status"))).toBe(true));
    expect(container).toBeEmptyDOMElement();
  });

  it("asks, shows the suggestion, and applies nothing until the reviewer accepts", async () => {
    const calls = backend(true, []);
    const onApplied = vi.fn();
    render(<AiSuggestionCard findingId={1} canAct onApplied={onApplied} />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Get AI suggestion" }));
    expect(await screen.findByText("QA-002 failed: measured height=0.")).toBeInTheDocument();
    expect(screen.getByText("verify before accepting")).toBeInTheDocument();
    expect(calls.some((c) => c.url.endsWith("/decision"))).toBe(false);
    expect(onApplied).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Accept suggestion" }));
    await waitFor(() => expect(calls.find((c) => c.url.endsWith("/decision"))?.body).toEqual({ accept: true }));
    expect(onApplied).toHaveBeenCalledOnce();
    expect(await screen.findByText("Reviewer decision: accepted")).toBeInTheDocument();
  });

  it("dismissing does not trigger a status reload", async () => {
    backend(true, [SUGGESTION]);
    const onApplied = vi.fn();
    render(<AiSuggestionCard findingId={1} canAct onApplied={onApplied} />);
    await userEvent.setup().click(await screen.findByRole("button", { name: "Dismiss" }));
    expect(await screen.findByText("Reviewer decision: dismissed")).toBeInTheDocument();
    expect(onApplied).not.toHaveBeenCalled();
  });

  it("read-only roles see the suggestion but no actions", async () => {
    backend(true, [SUGGESTION]);
    render(<AiSuggestionCard findingId={1} canAct={false} onApplied={() => {}} />);
    expect(await screen.findByText(/QA-002 failed/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
