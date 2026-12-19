import { Navigate, Route, Routes } from 'react-router-dom';
import { StaffLayout } from '@/shared/layouts/staff-layout';
import { frontOfficeRoutes } from '@/modules/front-office/routes';

export default function App() {
  return (
    <StaffLayout>
      <Routes>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        {frontOfficeRoutes.map(({ path, element }) => (
          <Route key={path} path={path} element={element} />
        ))}
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </StaffLayout>
  );
}
