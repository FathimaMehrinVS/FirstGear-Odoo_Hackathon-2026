import { lazy, Suspense, type ReactNode } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { CalendarDays, ClipboardCheck, Gamepad2 } from 'lucide-react';
import { StaffLayout } from '@/shared/layouts/staff-layout';
import { MobileLayout } from '@/shared/layouts/mobile-layout';
import { frontOfficeRoutes } from '@/modules/front-office/routes';
import { RequireRole } from '@/shared/auth/require-role';
import '@/modules/training/training.css';

const ParentViewPage = lazy(() => import('@/modules/front-office/pages/parent-view-page').then(module => ({ default: module.ParentViewPage })));
const RoadRushPage = lazy(() => import('@/modules/front-office/pages/road-rush-page').then(module => ({ default: module.RoadRushPage })));
const Training = lazy(() => import('@/modules/training/Training').then(module => ({ default: module.Training })));
const InstructorAttendance = lazy(() => import('@/modules/training/InstructorAttendance').then(module => ({ default: module.InstructorAttendance })));
const LoginPage = lazy(() => import('@/shared/auth/login-page').then(module => ({ default: module.LoginPage })));
const ActivationPage = lazy(() => import('@/shared/auth/activation-page').then(module => ({ default: module.ActivationPage })));
const LandingPage = lazy(() => import('@/modules/landing/landing-page').then(module => ({ default: module.LandingPage })));
const OwnerConsole = lazy(() => import('@/modules/front-office/pages/owner-console').then(module => ({ default: module.OwnerConsole })));
const LicensingPage = lazy(() => import('@/modules/front-office/pages/licensing-page').then(module => ({ default: module.LicensingPage })));
const FrontOfficeHomeRoute = lazy(() => import('@/modules/front-office/pages/front-office-home').then(module => ({ default: module.FrontOfficeHome })));
const EnquiriesRoute = lazy(() => import('@/modules/front-office/pages/enquiries-page').then(module => ({ default: module.EnquiriesPage })));

function RouteLoading() {
  return <main className="route-loading" role="status">Loading FirstGear…</main>;
}

function StaffAccess({ children }: { children: ReactNode }) {
  return <RequireRole roles={['owner', 'staff']}>{children}</RequireRole>;
}
function StaffRoutes() {
  return <StaffAccess><StaffLayout><Routes>
    <Route path="/" element={<Navigate to="/overview" replace />} />
    {frontOfficeRoutes.filter(({ path }) => !['/overview', '/enquiries', '/m/road-rush', '/p/:token'].includes(path)).map(({ path, element }) => <Route key={path} path={path} element={<RequireRole roles={['owner', 'staff']}>{element}</RequireRole>} />)}
    <Route path="/overview" element={<RequireRole roles={['staff']}><FrontOfficeHomeRoute /></RequireRole>} />
    <Route path="/enquiries" element={<RequireRole roles={['staff']}><EnquiriesRoute /></RequireRole>} />
    <Route path="/schedule" element={<RequireRole roles={['staff']}><Training /></RequireRole>} />
    <Route path="/licensing" element={<RequireRole roles={['staff']}><LicensingPage /></RequireRole>} />
    <Route path="/owner/*" element={<RequireRole roles={['owner']}><OwnerConsole /></RequireRole>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></StaffLayout></StaffAccess>;
}
export default function App() {
  const localPreview = import.meta.env.DEV && new URLSearchParams(window.location.search).get('preview') === '1'
  return <Suspense fallback={<RouteLoading />}><Routes>
    <Route path="/" element={<LandingPage />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/activate" element={<ActivationPage />} />
    <Route path="/p/:token" element={<ParentViewPage />} />
    <Route path="/m/road-rush" element={localPreview ? <RoadRushPage /> : <RequireRole roles={['learner']}><RoadRushPage /></RequireRole>} />
    <Route path="/m/home" element={localPreview ? <MobileLayout className="learner-training-shell" showAssistant navItems={[{ label: 'My training', path: '/m/home', icon: CalendarDays }, { label: 'Road Rush', path: '/m/road-rush?preview=1', icon: Gamepad2 }]}><Training previewLearner /></MobileLayout> : <RequireRole roles={['learner']}><MobileLayout className="learner-training-shell" showAssistant navItems={[{ label: 'My training', path: '/m/home', icon: CalendarDays }, { label: 'Road Rush', path: '/m/road-rush', icon: Gamepad2 }]}><Training /></MobileLayout></RequireRole>} />
    <Route path="/m/today" element={<RequireRole roles={['instructor']}><MobileLayout showAssistant navItems={[{ label: 'My day', path: '/m/today', icon: CalendarDays }, { label: 'Attendance', path: '/m/attendance', icon: ClipboardCheck }]}><Training /></MobileLayout></RequireRole>} />
    <Route path="/m/attendance" element={<RequireRole roles={['instructor']}><MobileLayout showAssistant navItems={[{ label: 'My day', path: '/m/today', icon: CalendarDays }, { label: 'Attendance', path: '/m/attendance', icon: ClipboardCheck }]}><InstructorAttendance /></MobileLayout></RequireRole>} />
    <Route path="*" element={<StaffRoutes />} />
  </Routes></Suspense>;
}
