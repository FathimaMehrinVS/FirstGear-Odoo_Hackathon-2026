import { BadgeIndianRupee, LayoutDashboard, Users, UserRoundPlus } from 'lucide-react';
import type { NavItem } from '@/shared/types/common';

export const frontOfficeNav: NavItem[] = [
  { label: 'Overview', path: '/overview', icon: LayoutDashboard },
  { label: 'Enquiries', path: '/enquiries', icon: UserRoundPlus },
  { label: 'Learners', path: '/learners', icon: Users },
  { label: 'Billing', path: '/billing', icon: BadgeIndianRupee },
];
