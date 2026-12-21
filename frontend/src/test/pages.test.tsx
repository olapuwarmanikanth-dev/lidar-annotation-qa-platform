import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { Finding } from "../api/types";
import { AuthProvider } from "../auth/AuthContext";
import { Layout } from "../components/Layout";
import { DatasetsPage } from "../pages/DatasetsPage";
import { FindingsPage } from "../pages/FindingsPage";
import { LoginPage } from "../pages/LoginPage";
import { mockApi, type Call } from "./mockApi";

const ME = { id: 2, email: "reviewer@demo.local", full_name: "R", role: "reviewer" };

function finding(id: number, over: Partial<Finding> = {}): Finding {
  return {
    id,
    qa_run_id: 1,
    rule_id: "QA-009",
    severity: "warning",
    frame_index: 30,
    object_key: `obj-${id}`,
    track_key: "trk",
    class_name: "car",
    measured_value: "90.2 m/s",
    threshold: "<= 60 m/s",
    explanation: "Centre moved too far.",
    suggested_action: "Check the box.",
    is_heuristic: true,
    status: "new",
    assignee_id: null,
    is_false_positive: false,
    waive_reason: null,
    updated_at: "2026-12-13T00:00:00Z",
    ...over,
  };
}

function withApp(ui: ReactNode, path = "/") {
  sessionStorage.setItem("lidarqa.token", "t");
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>,
  );
}

function findingsBackend(items: Finding[], status = 200): Call[] {
  return mockApi(({ method, url }) => {
    if (url.endsWith("/auth/me")) return { json: ME };
    if (url.endsWith("/auth/users")) return { json: [ME] };
    if (url.includes("/qa-runs")) return { json: { items: [{ id: 1, dataset_version_id: 1, counts: { total: items.length } }], total: 1, page: 1, page_size: 50 } };
    if (url.includes("/findings?")) {
      if (status !== 200) return { status, json: { detail: "Internal server error" } };
      return { json: { items, total: items.length, page: 1, page_size: 25 } };
    }
    const m = url.match(/\/findings\/(\d+)$/);
    if (m && method === "GET") return { json: { ...items.find((f) => f.id === Number(m[1])), reviews: [], comments: [] } };
    if (url.endsWith("/status") && method === "PATCH") return { json: { ...items[0], status: "in_review" } };
    return undefined;
  });
}

describe("LoginPage", () => {
  it("validates empty password and shows server errors", async () => {
    mockApi(({ url }) => (url.endsWith("/auth/login") ? { status: 401, json: { detail: "Invalid credentials" } } : undefined));
    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>,
    );
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter your email and password");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid credentials");
  });
});

describe("FindingsPage", () => {
  it("lists findings and sends filter changes to the API", async () => {
    const calls = findingsBackend([finding(1), finding(2, { rule_id: "QA-001", severity: "error" })]);
    withApp(<FindingsPage />, "/findings?run_id=1");
    expect(await screen.findByText("QA-001")).toBeInTheDocument();
    expect(screen.getAllByText("heuristic").length).toBeGreaterThan(0);
    await userEvent.setup().selectOptions(screen.getByLabelText("Severity"), "error");
    await waitFor(() => expect(calls.some((c) => c.url.includes("severity=error"))).toBe(true));
  });

  it("requires a reason to waive and sends status transitions", async () => {
    const calls = findingsBackend([finding(1)]);
    withApp(<FindingsPage />, "/findings?run_id=1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "QA-009" }));
    const panel = await screen.findByRole("complementary", { name: "Finding detail" });
    await user.click(await within(panel).findByRole("button", { name: "Mark waived" }));
    expect(within(panel).getByRole("alert")).toHaveTextContent("requires a reason");
    expect(calls.some((c) => c.method === "PATCH")).toBe(false);
    await user.click(within(panel).getByRole("button", { name: "Mark in review" }));
    await waitFor(() =>
      expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ to_status: "in_review", reason: null }),
    );
  });

  it("shows an error state with retry when the API fails", async () => {
    findingsBackend([], 500);
    withApp(<FindingsPage />, "/findings?run_id=1");
    expect(await screen.findByText("Internal server error")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("shows an empty state", async () => {
    findingsBackend([]);
    withApp(<FindingsPage />, "/findings?run_id=1");
    expect(await screen.findByText("No findings match these filters")).toBeInTheDocument();
  });
});

describe("DatasetsPage import form", () => {
  it("validates input before uploading", async () => {
    const calls = mockApi(({ url }) => {
      if (url.endsWith("/auth/me")) return { json: { ...ME, role: "annotator" } };
      if (url.includes("/projects")) return { json: { items: [{ id: 1, name: "Demo" }], total: 1, page: 1, page_size: 200 } };
      if (url.includes("/datasets")) return { json: { items: [], total: 0, page: 1, page_size: 200 } };
      if (url.includes("/rule-sets")) return { json: [] };
      return undefined;
    });
    withApp(<DatasetsPage />);
    // applyAccept: false simulates a user choosing "All files" in the picker, bypassing accept=".json,.csv"
    const user = userEvent.setup({ applyAccept: false });
    await user.click(await screen.findByRole("button", { name: "Import" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Choose a project");
    await user.type(screen.getByLabelText("Dataset name"), "set-a");
    await user.upload(screen.getByLabelText("File (.json or .csv)"), new File(["x"], "evil.exe"));
    await user.click(screen.getByRole("button", { name: "Import" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Only .json and .csv");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
    expect(await screen.findByText("No datasets yet")).toBeInTheDocument();
  });
});

describe("Layout", () => {
  it("toggles the mobile menu and hides admin links from non-admins", async () => {
    mockApi(({ url }) => (url.endsWith("/auth/me") ? { json: ME } : undefined));
    withApp(<Layout />);
    const btn = await screen.findByRole("button", { name: "Menu" });
    expect(btn).toHaveAttribute("aria-expanded", "false");
    await userEvent.setup().click(btn);
    expect(btn).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("navigation", { name: "Main" })).toHaveClass("open");
    expect(screen.queryByRole("link", { name: "Audit log" })).not.toBeInTheDocument();
  });
});

describe("guest demo", () => {
  it("signs in as a read-only guest from the sign-in page", async () => {
    const calls = mockApi(({ method, url }) => {
      if (url.endsWith("/auth/guest") && method === "GET") return { json: { enabled: true } };
      if (url.endsWith("/auth/guest") && method === "POST") return { json: { access_token: "g", expires_in: 1800 } };
      if (url.endsWith("/auth/me")) return { json: { ...ME, role: "viewer", is_guest: true } };
      return undefined;
    });
    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>,
    );
    await userEvent.setup().click(await screen.findByRole("button", { name: "Enter the demo" }));
    expect(screen.queryByLabelText("Password")).toBeNull();
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url.endsWith("/auth/guest"))).toBe(true));
  });

  it("shows no guest button when guest mode is off", async () => {
    mockApi(({ url }) => (url.endsWith("/auth/guest") ? { json: { enabled: false } } : undefined));
    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("button", { name: /guest/ })).toBeNull());
  });

  it("labels a guest session as read-only", async () => {
    mockApi(({ url }) => (url.endsWith("/auth/me") ? { json: { ...ME, role: "viewer", is_guest: true } } : undefined));
    withApp(<Layout />);
    expect(await screen.findByRole("note")).toHaveTextContent("Guest demo: read-only");
  });
});
