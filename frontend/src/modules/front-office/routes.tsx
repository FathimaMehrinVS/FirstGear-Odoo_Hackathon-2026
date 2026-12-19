import type { AppRoute } from '@/shared/types/common';
import { BillingPage } from './pages/billing-page';
import { EnquiriesPage } from './pages/enquiries-page';
import { FrontOfficeHome } from './pages/front-office-home';
import { InvoiceDetailPage } from './pages/invoice-detail-page';
import { LearnerDetailPage } from './pages/learner-detail-page';
import { LearnersPage } from './pages/learners-page';
import { ParentViewPage } from './pages/parent-view-page';
import { RoadRushPage } from './pages/road-rush-page';

export const frontOfficeRoutes: AppRoute[] = [
  { path: '/overview', element: <FrontOfficeHome /> },
  { path: '/enquiries', element: <EnquiriesPage /> },
  { path: '/learners', element: <LearnersPage /> },
  { path: '/learners/:id', element: <LearnerDetailPage /> },
  { path: '/billing', element: <BillingPage /> },
  { path: '/billing/invoices/:id', element: <InvoiceDetailPage /> },
  { path: '/p/:token', element: <ParentViewPage /> },
  { path: '/m/road-rush', element: <RoadRushPage /> },
];
