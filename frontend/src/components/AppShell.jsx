import { Outlet } from "react-router-dom";
import { useAuth } from "../AuthContext";

export default function AppShell() {
  const { user, logout } = useAuth();
  return (
    <>
      <header className="topbar">
        <div className="container topbar-inner">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">JT</span>
            Job Tracker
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