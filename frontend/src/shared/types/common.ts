import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';

export type Role = 'owner' | 'staff' | 'instructor' | 'learner' | 'parent';

export type AppRoute = {
  path: string;
  element: ReactNode;
  roles?: Role[];
};

export type NavItem = {
  label: string;
  path: string;
  icon: LucideIcon;
  roles?: Role[];
};

export type Page<T> = {
  items: T[];
  total: number;
};

export type ApiError = {
  status: number;
  code: string;
  message: string;
  timestamp: string;
};
