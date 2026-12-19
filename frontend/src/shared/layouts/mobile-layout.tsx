import { AssistantWidget } from '@/modules/training/AssistantWidget';
import type { ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import type { NavItem } from '@/shared/types/common';

type MobileLayoutProps = { children: ReactNode; navItems: NavItem[]; className?: string; showAssistant?: boolean };

export function MobileLayout({ children, navItems, className = '', showAssistant = false }: MobileLayoutProps) {
  return (
    <div className={`mobile-shell ${className}`.trim()}>
      <main className="mobile-content">{children}</main>
      <nav className="bottom-nav" aria-label="Mobile navigation">
        {navItems.map(({ label, path, icon: Icon }) => (
          <NavLink key={path} to={path} className={({ isActive }) => `bottom-nav-link${isActive ? ' active' : ''}`}>
            <Icon aria-hidden="true" /><span>{label}</span>
          </NavLink>
        ))}
      </nav>
      {showAssistant && <AssistantWidget />}
    </div>
  );
}
