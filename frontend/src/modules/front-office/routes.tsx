import type { AppRoute } from '@/shared/types/common';
import { FrontOfficeHome } from './pages/front-office-home';
import { FrontOfficePlaceholder } from './pages/front-office-placeholder';

export const frontOfficeRoutes: AppRoute[] = [
  { path: '/overview', element: <FrontOfficeHome /> },
  { path: '/enquiries', element: <FrontOfficePlaceholder title="Enquiries" /> },
  { path: '/learners', element: <FrontOfficePlaceholder title="Learners" /> },
  { path: '/billing', element: <FrontOfficePlaceholder title="Billing" /> },
];
