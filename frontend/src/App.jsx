import { Route, Routes } from "react-router-dom";
import AppShell from "./components/AppShell";
import ApplicationsPage from "./pages/ApplicationsPage";
import AuthPage from "./pages/AuthPage";
import ProtectedRoute from "./ProtectedRoute";
import ResumesPage from "./pages/ResumesPage";


export default function App() {
  return (
    <Routes>
      <Route path="/cvs" element={<ResumesPage />} />
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<ApplicationsPage />} />
        </Route>
      </Route>
    </Routes>
  );
}