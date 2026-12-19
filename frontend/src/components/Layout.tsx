import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

const LINKS: { to: string; label: string; admin?: boolean }[] = [
  { to: "/", label: "Dashboard" },
  { to: "/datasets", label: "Datasets" },
  { to: "/viewer", label: "3D Viewer" },
  { to: "/findings", label: "Findings" },
  { to: "/rule-sets", label: "Rule sets" },
  { to: "/sop", label: "SOP & calibration" },
  { to: "/audit", label: "Audit log", admin: true },
];

export function Layout() {
  const { user, logout, can } = useAuth();
  const [open, setOpen] = useState(false);
  return (
    <div className="app">
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <header className="topbar">
        <button
          type="button"
          className="btn menu-btn"
          aria-expanded={open}
          aria-controls="sidenav"
          onClick={() => setOpen((o) => !o)}
        >
          Menu
        </button>
        <span className="brand">LiDAR Annotation QA</span>
        <span className="topbar-user">
          <span className="muted">
            {user?.email} · <strong>{user?.role}</strong>
          </span>
          <button type="button" className="btn btn-ghost" onClick={logout}>
            Sign out
          </button>
        </span>
      </header>
      <nav id="sidenav" className={`sidenav ${open ? "open" : ""}`} aria-label="Main">
        {LINKS.filter((l) => !l.admin || can("admin")).map((l) => (
          <NavLink key={l.to} to={l.to} end={l.to === "/"} onClick={() => setOpen(false)}>
            {l.label}
          </NavLink>
        ))}
        <p className="nav-note">Portfolio demo · all bundled data is synthetic</p>
      </nav>
      <main id="main" className="content" tabIndex={-1}>
        {user?.is_guest && (
          <p className="guest-banner" role="note">
            Guest demo: read-only. Reviewing, commenting and imports are turned off. All scenes are synthetic.
          </p>
        )}
        <Outlet />
        <footer className="app-credit">
          Created and maintained by Manikanth Olapuwar ·{" "}
          <a href="https://github.com/olapuwarmanikanth-dev/lidar-annotation-qa-platform">Source on GitHub</a> · MIT License
        </footer>
      </main>
    </div>
  );
}
