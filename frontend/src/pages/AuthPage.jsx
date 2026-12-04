import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext";
import { errorMessage } from "../errors";

export default function AuthPage({ mode }) {
  const isLogin = mode === "login";
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await (isLogin ? login(email, password) : register(email, password));
      navigate("/", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={{ maxWidth: 360, margin: "4rem auto" }}>
      <h1>{isLogin ? "Log in" : "Create account"}</h1>
      <form onSubmit={onSubmit}>
        <label>Email
          <input type="email" value={email} required autoComplete="email"
                 onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>Password
          <input type="password" value={password} required
                 autoComplete={isLogin ? "current-password" : "new-password"}
                 onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && (
          <p role="alert" style={{ color: "crimson", whiteSpace: "pre-line" }}>{error}</p>
        )}
        <button disabled={busy}>
          {busy ? "Please wait..." : isLogin ? "Log in" : "Sign up"}
        </button>
      </form>
      <p>
        {isLogin
          ? <>No account? <Link to="/register">Sign up</Link></>
          : <>Already registered? <Link to="/login">Log in</Link></>}
      </p>
    </main>
  );
}