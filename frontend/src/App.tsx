import { Routes, Route, Navigate } from 'react-router-dom';
import type { ReactNode } from 'react';
import { CalendarDays, Gamepad2 } from 'lucide-react';
import { StaffLayout } from '@/shared/layouts/staff-layout';
import { MobileLayout } from '@/shared/layouts/mobile-layout';
import { frontOfficeRoutes } from '@/modules/front-office/routes';
import { ParentViewPage } from '@/modules/front-office/pages/parent-view-page';
import { RoadRushPage } from '@/modules/front-office/pages/road-rush-page';
import { Training } from '@/modules/training/Training';
import { LoginPage } from '@/shared/auth/login-page';
import { LandingPage } from '@/modules/landing/landing-page';
import { RequireRole } from '@/shared/auth/require-role';
import { withMocks } from '@/shared/api/api-client';
import '@/modules/training/training.css';

function StaffAccess({ children }: { children: ReactNode }) {
  return withMocks() ? children : <RequireRole roles={['owner', 'staff']}>{children}</RequireRole>;
}
function StaffRoutes() {
  return <StaffAccess><StaffLayout additionalNav={[{ label: 'Schedule', path: '/schedule', icon: CalendarDays }]}><Routes>
    <Route path="/" element={<Navigate to="/overview" replace />} />
    {frontOfficeRoutes.filter(({ path }) => !path.startsWith('/m/') && !path.startsWith('/p/')).map(({ path, element }) => <Route key={path} path={path} element={element} />)}
    <Route path="/schedule" element={<RequireRole roles={['staff', 'owner']}><Training /></RequireRole>} />
    <Route path="*" element={<Navigate to="/overview" replace />} />
  </Routes></StaffLayout></StaffAccess>;
}
export default function App() {
  return <Routes>
    <Route path="/" element={<LandingPage />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/p/:token" element={<ParentViewPage />} />
    <Route path="/m/road-rush" element={withMocks() ? <RoadRushPage /> : <RequireRole roles={['learner']}><RoadRushPage /></RequireRole>} />
    <Route path="/m/home" element={<RequireRole roles={['learner']}><MobileLayout navItems={[{ label: 'My training', path: '/m/home', icon: CalendarDays }, { label: 'Road Rush', path: '/m/road-rush', icon: Gamepad2 }]}><Training /></MobileLayout></RequireRole>} />
    <Route path="/m/today" element={<RequireRole roles={['instructor']}><MobileLayout navItems={[{ label: 'My day', path: '/m/today', icon: CalendarDays }]}><Training /></MobileLayout></RequireRole>} />
    <Route path="*" element={<StaffRoutes />} />
  </Routes>;
}
