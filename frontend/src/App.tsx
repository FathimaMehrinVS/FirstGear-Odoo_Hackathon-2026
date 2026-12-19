import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { StaffLayout } from '@/shared/layouts/staff-layout';
import { frontOfficeRoutes } from '@/modules/front-office/routes';
import { ParentViewPage } from '@/modules/front-office/pages/parent-view-page';
import { RoadRushPage } from '@/modules/front-office/pages/road-rush-page';

function StaffRoutes() {
  return (
    <StaffLayout>
      <Routes>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        {frontOfficeRoutes.map(({ path, element }) => <Route key={path} path={path} element={element} />)}
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </StaffLayout>
  );
}

export default function App() {
  const { pathname } = useLocation();
  if (pathname.startsWith('/p/')) return <Routes><Route path="/p/:token" element={<ParentViewPage />} /></Routes>;
  if (pathname === '/m/road-rush') return <RoadRushPage />;
  return <StaffRoutes />;
}
