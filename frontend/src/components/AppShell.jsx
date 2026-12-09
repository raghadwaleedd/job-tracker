import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../AuthContext";

export default function AppShell() {
  const { user, logout } = useAuth();
  return (
    <>
      <header className="topbar">
        <div className="container topbar-inner">
          <div className="topbar-left">
            <div className="brand">
              <span className="brand-mark" aria-hidden="true">JT</span>
              <span className="hide-sm">Job Tracker</span>
            </div>
            <nav className="nav" aria-label="Main">
              <NavLink to="/" end>Applications</NavLink>
              <NavLink to="/cvs">My CVs</NavLink>
            </nav>
          </div>
          <div className="topbar-user">
            <span className="muted hide-sm">{user.email}</span>
            <button className="btn btn-ghost btn-sm" onClick={logout}>Log out</button>
          </div>
        </div>
      </header>
      <main className="container page">
        <Outlet />
      </main>
    </>
  );
}