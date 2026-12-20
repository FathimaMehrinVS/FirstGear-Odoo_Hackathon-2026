import { AssistantWidget } from '@/modules/training/AssistantWidget';
import { CalendarDays } from 'lucide-react';
import { NavLink, useLocation } from 'react-router-dom';
import { ownerNav, staffNav } from '@/modules/front-office/nav';
import type { NavItem } from '@/shared/types/common';
import type { ReactNode } from 'react';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import { useAuth } from '@/shared/auth/auth-context';
import { AccountMenu } from '@/shared/auth/account-menu';

import { ToastViewport } from '@/shared/components/toast-viewport';

type StaffLayoutProps = { children: ReactNode; additionalNav?: NavItem[] };

export function StaffLayout({ children, additionalNav = [] }: StaffLayoutProps) {
  const { user } = useAuth();
  const navItems = user?.role === 'owner' ? ownerNav : [...staffNav, ...additionalNav];

  const { pathname } = useLocation();
  const page = navItems.find(item => pathname.startsWith(item.path))?.label;
  const showAssistant = user?.role === 'owner'
    ? ['/owner/dashboard', '/owner/reports', '/billing'].includes(pathname)
    : ['/overview', '/enquiries', '/schedule', '/billing'].includes(pathname);
  const date = new Intl.DateTimeFormat('en-IN', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' }).format(new Date());

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink className="brand" to={user?.role === 'owner' ? '/owner/dashboard' : '/overview'} aria-label="First Gear home">
          <FirstGearBrand />
        </NavLink>
        <div className="nav-caption">{user?.role === 'owner' ? 'OWNER' : 'STAFF'} WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ label, path, icon: Icon }) => (
            <NavLink key={path} to={path} className={({ isActive }) => `side-nav-link${isActive ? ' active' : ''}`}>
              <Icon aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">

          <AccountMenu sidebar/>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <NavLink to={user?.role === 'owner' ? '/owner/dashboard' : '/overview'}>{user?.role === 'owner' ? 'Owner office' : 'Front office'}</NavLink>
            <span className="crumb-slash" aria-hidden="true">/</span>
            <strong aria-current="page">{page}</strong>
          </nav>
          <div className="topbar-actions">
            <span className="office-date"><CalendarDays size={15} />{date}</span>
            <span className="topbar-divider" />
            <AccountMenu/>
          </div>
        </header>
        <nav className="compact-nav" aria-label="Mobile workspace">
          {navItems.map(({ label, path, icon: Icon }) => (
            <NavLink key={path} to={path}><Icon size={18} /><span>{label}</span></NavLink>
          ))}
        </nav>
        <div className="page-content">{children}</div>
        <ToastViewport />
      </main>
      {showAssistant && <AssistantWidget />}
    </div>
  );
}
