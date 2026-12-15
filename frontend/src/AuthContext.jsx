import { createContext, useCallback, useContext, useEffect, useState } from "react";
import api from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/auth/csrf/").catch(() => {});
    api.get("/auth/me/")
      .then((res) => setUser(res.data))
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (email, password) => {
    await api.get("/auth/csrf/");
    const res = await api.post("/auth/login/", { email, password });
    setUser(res.data);
  }, []);

  const register = useCallback(async (email, password) => {
    await api.get("/auth/csrf/");
    const res = await api.post("/auth/register/", { email, password });
    setUser(res.data);
  }, []);

  const logout = useCallback(async () => {
    await api.post("/auth/logout/");
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}