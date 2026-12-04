import { Route, Routes } from "react-router-dom";
import AuthPage from "./pages/AuthPage";
import ApplicationsPage from "./pages/ApplicationsPage";
import ProtectedRoute from "./ProtectedRoute";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/" element={<ApplicationsPage />} />
      </Route>
    </Routes>
  );
}