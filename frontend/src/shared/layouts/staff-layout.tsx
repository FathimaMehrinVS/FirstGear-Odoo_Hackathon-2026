import { Bell, ChevronDown, CircleHelp, LogOut } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { frontOfficeNav } from '@/modules/front-office/nav';
import type { NavItem } from '@/shared/types/common';
import type { ReactNode } from 'react';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import { useAuth } from '@/shared/auth/auth-context';
import { Link } from 'react-router-dom';
import { ToastViewport } from '@/shared/components/toast-viewport';

type StaffLayoutProps = { children: ReactNode; additionalNav?: NavItem[] };

export function StaffLayout({ children, additionalNav = [] }: StaffLayoutProps) {
  const { user, logout } = useAuth();
  const name = user?.full_name ?? 'Demo workspace';
  const initials = name.split(' ').map(part => part[0]).slice(0, 2).join('');
  const navItems = [...frontOfficeNav, ...additionalNav];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink className="brand" to="/overview" aria-label="First Gear home">
          <FirstGearBrand />
        </NavLink>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ label, path, icon: Icon }) => (
            <NavLink key={path} to={path} className={({ isActive }) => `side-nav-link${isActive ? ' active' : ''}`}>
              <Icon aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <Link className="help-link" to="/login"><CircleHelp /><span>School sign-in</span></Link>
          <div className="profile-card">
            <span className="avatar">{initials}</span>
            <span className="profile-copy"><strong>{name}</strong><small>{user?.role ?? 'Preview mode'}</small></span>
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
            <span className="avatar avatar-small">{initials}</span>
            <span className="topbar-name">{name}</span>{user && <button className="icon-button" aria-label="Sign out" onClick={logout}><LogOut /></button>}
            <ChevronDown className="chevron-small" />
          </div>
        </header>
        <div className="page-content">{children}</div>
        <ToastViewport />
      </main>
    </div>
  );
}
