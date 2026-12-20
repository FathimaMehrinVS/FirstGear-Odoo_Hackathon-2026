import { BadgeIndianRupee, BarChart3, CalendarDays, CarFront, ClipboardList, LayoutDashboard, Settings2, Users, UserRoundPlus, UserRoundCog } from 'lucide-react';
import type { NavItem } from '@/shared/types/common';

export const staffNav: NavItem[] = [
  { label: 'Operations', path: '/overview', icon: LayoutDashboard },
  { label: 'Enquiries', path: '/enquiries', icon: UserRoundPlus },
  { label: 'Learners', path: '/learners', icon: Users },
  { label: 'Schedule & instructors', path: '/schedule', icon: CalendarDays },
  { label: 'Billing', path: '/billing', icon: BadgeIndianRupee },
  { label: 'Licensing', path: '/licensing', icon: ClipboardList },
];

export const ownerNav: NavItem[] = [
  { label: 'Business dashboard', path: '/owner/dashboard', icon: LayoutDashboard },
  { label: 'Courses & pricing', path: '/owner/courses', icon: Settings2 },
  { label: 'Staff access', path: '/owner/staff', icon: Users },
  { label: 'Instructors', path: '/owner/instructors', icon: UserRoundCog },
  { label: 'Fleet', path: '/owner/fleet', icon: CarFront },
  { label: 'Finance', path: '/billing', icon: BadgeIndianRupee },
  { label: 'Reports', path: '/owner/reports', icon: BarChart3 },
];

export const frontOfficeNav = staffNav;
