import type { AppRoute } from '@/shared/types/common';
import { lazy } from 'react';

const BillingPage = lazy(() => import('./pages/billing-page').then(module => ({ default: module.BillingPage })));
const EnquiriesPage = lazy(() => import('./pages/enquiries-page').then(module => ({ default: module.EnquiriesPage })));
const FrontOfficeHome = lazy(() => import('./pages/front-office-home').then(module => ({ default: module.FrontOfficeHome })));
const InvoiceDetailPage = lazy(() => import('./pages/invoice-detail-page').then(module => ({ default: module.InvoiceDetailPage })));
const LearnerDetailPage = lazy(() => import('./pages/learner-detail-page').then(module => ({ default: module.LearnerDetailPage })));
const LearnersPage = lazy(() => import('./pages/learners-page').then(module => ({ default: module.LearnersPage })));
const ParentViewPage = lazy(() => import('./pages/parent-view-page').then(module => ({ default: module.ParentViewPage })));
const RoadRushPage = lazy(() => import('./pages/road-rush-page').then(module => ({ default: module.RoadRushPage })));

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
