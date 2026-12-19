import type { AppRoute } from '@/shared/types/common';
import { FrontOfficeHome } from './pages/front-office-home';
import { FrontOfficePlaceholder } from './pages/front-office-placeholder';
import { EnquiriesPage } from './pages/enquiries-page';
import { LearnersPage } from './pages/learners-page';
import { LearnerDetailPage } from './pages/learner-detail-page';

export const frontOfficeRoutes: AppRoute[] = [
  { path: '/overview', element: <FrontOfficeHome /> },
  { path: '/enquiries', element: <EnquiriesPage /> },
  { path: '/learners', element: <LearnersPage /> },
  { path: '/learners/:id', element: <LearnerDetailPage /> },
  { path: '/billing', element: <FrontOfficePlaceholder title="Billing" /> },
];
