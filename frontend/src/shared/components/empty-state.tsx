import type { ReactNode } from 'react';
import { Inbox } from 'lucide-react';

type EmptyStateProps = { title: string; description?: string; action?: ReactNode; compact?: boolean };

export function EmptyState({ title, description, action, compact = false }: EmptyStateProps) {
  return <div className={`empty-state${compact ? ' compact' : ''}`}><span className="empty-icon"><Inbox /></span><strong>{title}</strong>{description && <p>{description}</p>}{action}</div>;
}
