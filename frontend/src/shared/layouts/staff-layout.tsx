import { Bell, ChevronDown, CircleHelp } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { frontOfficeNav } from '@/modules/front-office/nav';
import type { NavItem } from '@/shared/types/common';
import type { ReactNode } from 'react';
import { ToastViewport } from '@/shared/components/toast-viewport';

type StaffLayoutProps = { children: ReactNode; additionalNav?: NavItem[] };

export function StaffLayout({ children, additionalNav = [] }: StaffLayoutProps) {
  const navItems = [...frontOfficeNav, ...additionalNav];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink className="brand" to="/overview" aria-label="First Gear home">
          <span className="brand-mark">F</span>
          <span className="brand-copy"><strong>First Gear</strong><small>DRIVING SCHOOL</small></span>
        </NavLink>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ label, path, icon: Icon }) => (
            <NavLink key={path} to={path} className={({ isActive }) => `side-nav-link${isActive ? ' active' : ''}`}>
              <Icon aria-hidden="true" />
              <span>{label}</span>
              {label === 'Enquiries' && <span className="nav-count">8</span>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button className="help-link" type="button"><CircleHelp /><span>Help & support</span></button>
          <div className="profile-card">
            <span className="avatar">AS</span>
            <span className="profile-copy"><strong>Admin Staff</strong><small>Front office</small></span>
            <ChevronDown className="profile-chevron" />
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb"><span>First Gear</span><span className="crumb-slash">/</span><strong>Front Office</strong></div>
          <div className="topbar-actions">
            <button className="icon-button notification-button" aria-label="Notifications" type="button"><Bell /><i /></button>
            <span className="topbar-divider" />
            <span className="avatar avatar-small">AS</span>
            <span className="topbar-name">Admin Staff</span>
            <ChevronDown className="chevron-small" />
          </div>
        </header>
        <div className="page-content">{children}</div>
        <ToastViewport />
      </main>
    </div>
  );
}
