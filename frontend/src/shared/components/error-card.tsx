import { CircleAlert, RotateCcw } from 'lucide-react';

type ErrorCardProps = { title?: string; message: string; onRetry?: () => void };

export function ErrorCard({ title = 'We could not load this', message, onRetry }: ErrorCardProps) {
  return <div className="error-card" role="alert"><CircleAlert /><div><strong>{title}</strong><p>{message}</p>{onRetry && <button className="text-button" type="button" onClick={onRetry}><RotateCcw /> Try again</button>}</div></div>;
}
