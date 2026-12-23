import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { UserRole } from "./api/types";
import { AuthProvider, homePath, useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { ToastProvider } from "./components/Toast";
import { Spinner } from "./components/ui";
import { AdminDashboard } from "./pages/admin/AdminDashboard";
import { AdminEmergencies } from "./pages/admin/AdminEmergencies";
import { AdminRescuers } from "./pages/admin/AdminRescuers";
import { AdminUsers } from "./pages/admin/AdminUsers";
import { AnimalDetail } from "./pages/animals/AnimalDetail";
import { AnimalForm } from "./pages/animals/AnimalForm";
import { AnimalList } from "./pages/animals/AnimalList";
import { Login } from "./pages/auth/Login";
import { Register } from "./pages/auth/Register";
import { RegisterRescuer } from "./pages/auth/RegisterRescuer";
import { NotFound } from "./pages/common/NotFound";
import { Notifications } from "./pages/common/Notifications";
import { Profile } from "./pages/common/Profile";
import { LostFoundBrowse } from "./pages/lostfound/LostFoundBrowse";
import { LostFoundCreate } from "./pages/lostfound/LostFoundCreate";
import { LostFoundDetail } from "./pages/lostfound/LostFoundDetail";
import { LostFoundMine } from "./pages/lostfound/LostFoundMine";
import { RescuerDashboard } from "./pages/rescuer/RescuerDashboard";
import { RescuerProfilePage } from "./pages/rescuer/RescuerProfilePage";
import { Assistant } from "./pages/user/Assistant";
import { EmergencyDetail } from "./pages/user/EmergencyDetail";
import { Home } from "./pages/user/Home";
import { MyReports } from "./pages/user/MyReports";
import { ReportEmergency } from "./pages/user/ReportEmergency";

/** Logged-in area: sends visitors to /login and wrong roles to their own home page. */
function Protected({ roles, children }: { roles?: UserRole[]; children: ReactNode }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <div className="center-screen"><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homePath(user.role)} replace />;
  return <>{children}</>;
}

function RootRedirect() {
  const { user, ready } = useAuth();
  if (!ready) return <div className="center-screen"><Spinner /></div>;
  return <Navigate to={user ? homePath(user.role) : "/login"} replace />;
}

const ALL: UserRole[] = ["USER", "RESCUER", "ADMIN"];
const REPORTERS: UserRole[] = ["USER", "RESCUER"];

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route path="/" element={<RootRedirect />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/register/rescuer" element={<RegisterRescuer />} />

            <Route element={<Protected roles={ALL}><Layout /></Protected>}>
              {/* Public user (also available to rescuers) */}
              <Route path="/home" element={<Protected roles={REPORTERS}><Home /></Protected>} />
              <Route path="/emergencies" element={<Protected roles={REPORTERS}><MyReports /></Protected>} />
              <Route path="/emergencies/new" element={<Protected roles={REPORTERS}><ReportEmergency /></Protected>} />
              <Route path="/emergencies/:id" element={<EmergencyDetail />} />
              <Route path="/animals" element={<Protected roles={REPORTERS}><AnimalList /></Protected>} />
              <Route path="/animals/new" element={<Protected roles={REPORTERS}><AnimalForm /></Protected>} />
              <Route path="/animals/:id" element={<Protected roles={REPORTERS}><AnimalDetail /></Protected>} />
              <Route path="/animals/:id/edit" element={<Protected roles={REPORTERS}><AnimalForm /></Protected>} />

              {/* Everyone */}
              <Route path="/lost-found" element={<LostFoundBrowse />} />
              <Route path="/lost-found/new" element={<LostFoundCreate />} />
              <Route path="/lost-found/mine" element={<LostFoundMine />} />
              <Route path="/lost-found/:id" element={<LostFoundDetail />} />
              <Route path="/assistant" element={<Assistant />} />
              <Route path="/notifications" element={<Notifications />} />
              <Route path="/profile" element={<Profile />} />

              {/* Rescuer */}
              <Route path="/rescuer" element={<Protected roles={["RESCUER"]}><RescuerDashboard /></Protected>} />
              <Route path="/rescuer/profile" element={<Protected roles={["RESCUER"]}><RescuerProfilePage /></Protected>} />

              {/* Admin */}
              <Route path="/admin" element={<Protected roles={["ADMIN"]}><AdminDashboard /></Protected>} />
              <Route path="/admin/emergencies" element={<Protected roles={["ADMIN"]}><AdminEmergencies /></Protected>} />
              <Route path="/admin/rescuers" element={<Protected roles={["ADMIN"]}><AdminRescuers /></Protected>} />
              <Route path="/admin/users" element={<Protected roles={["ADMIN"]}><AdminUsers /></Protected>} />

              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
