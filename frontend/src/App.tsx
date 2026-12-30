import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AppNavigation } from "./components/AppNavigation";
import Dashboard from "./pages/dashboard/dashboard";
import Login from "./pages/login/login";
import Problems from "./pages/problems/problems";

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading, error } = useAuth();
  if (loading) return <main role="status">Checking your session…</main>;
  if (error) return <main role="alert">{error}</main>;
  if (!user) return <Navigate to="/login" replace />;
  return <><AppNavigation />{children}</>;
}

function LoginRoute() {
  const { user, loading, error } = useAuth();
  if (loading) return <main role="status">Checking your session…</main>;
  if (error) return <main role="alert">{error}</main>;
  return user ? <Navigate to="/dashboard" replace /> : <Login />;
}

function HomeRoute() {
  const { user, loading, error } = useAuth();
  if (loading) return <main role="status">Checking your session…</main>;
  if (error) return <main role="alert">{error}</main>;
  return <Navigate to={user ? "/dashboard" : "/login"} replace />;
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<HomeRoute />} />
          <Route path="/login" element={<LoginRoute />} />
          <Route path="/problems" element={<RequireAuth><Problems /></RequireAuth>} />
          <Route path="/dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
