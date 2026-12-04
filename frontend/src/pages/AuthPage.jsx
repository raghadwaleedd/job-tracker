import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext";
import { fieldErrors } from "../errors";

export default function AuthPage({ mode }) {
  const isLogin = mode === "login";
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  async function onSubmit(e) {
    e.preventDefault();
    setErrors({});
    setBusy(true);
    try {
      await (isLogin ? login(email, password) : register(email, password));
      navigate("/", { replace: true });
    } catch (err) {
      setErrors(fieldErrors(err));
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <aside className="auth-brand">
        <div className="brand">
          <span className="brand-mark" style={{ background: "#fff", color: "#4338ca" }}>JT</span>
          Job Tracker
        </div>
        <div>
          <h2>Every application, in one place.</h2>
          <ul>
            <li>✓ Keep the company, contact and posting together</li>
            <li>✓ See your pipeline by status at a glance</li>
            <li>✓ Never miss a follow-up</li>
          </ul>
        </div>
        <span style={{ opacity: 0.7, fontSize: ".875rem" }}>Your data stays private to your account.</span>
      </aside>

      <main className="auth-main">
        <div className="auth-card">
          <div>
            <h1>{isLogin ? "Welcome back" : "Create your account"}</h1>
            <p className="muted">
              {isLogin ? "Log in to continue your job search." : "Start tracking your applications."}
            </p>
          </div>

          <form onSubmit={onSubmit}>
            {errors._general && <p className="alert" role="alert">{errors._general}</p>}

            <label className="field">
              <span className="field-label">Email</span>
              <input
                type="email" required autoComplete="email" autoFocus
                value={email} onChange={(e) => setEmail(e.target.value)}
                aria-invalid={Boolean(errors.email)} placeholder="you@example.com"
              />
              {errors.email && <span className="field-error">{errors.email}</span>}
            </label>

            <label className="field">
              <span className="field-label">Password</span>
              <span className="pw-wrap">
                <input
                  type={show ? "text" : "password"} required
                  autoComplete={isLogin ? "current-password" : "new-password"}
                  value={password} onChange={(e) => setPassword(e.target.value)}
                  aria-invalid={Boolean(errors.password)}
                />
                <button type="button" className="pw-toggle" onClick={() => setShow((s) => !s)}>
                  {show ? "Hide" : "Show"}
                </button>
              </span>
              {errors.password && <span className="field-error">{errors.password}</span>}
              {!isLogin && !errors.password && (
                <span className="muted" style={{ fontSize: ".8125rem" }}>
                  At least 8 characters. Avoid common or all-numeric passwords.
                </span>
              )}
            </label>

            <button className="btn btn-primary" disabled={busy}>
              {busy ? "Please wait…" : isLogin ? "Log in" : "Create account"}
            </button>
          </form>

          <p className="muted">
            {isLogin ? (
              <>No account? <Link to="/register">Sign up</Link></>
            ) : (
              <>Already registered? <Link to="/login">Log in</Link></>
            )}
          </p>
        </div>
      </main>
    </div>
  );
}