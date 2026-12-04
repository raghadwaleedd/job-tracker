import { useAuth } from "../AuthContext";

export default function Home() {
  const { user, logout } = useAuth();
  return (
    <main style={{ maxWidth: 720, margin: "2rem auto" }}>
      <h1>My applications</h1>
      <p>Logged in as {user.email}</p>
      <button onClick={logout}>Log out</button>
    </main>
  );
}