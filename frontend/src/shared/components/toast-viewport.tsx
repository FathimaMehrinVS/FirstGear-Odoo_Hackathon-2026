import { useEffect, useState } from 'react';
import { CircleCheck, CircleX, X } from 'lucide-react';

type ToastMessage = { id: number; message: string; tone: 'success' | 'error' };

export function ToastViewport() {
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  useEffect(() => {
    const listener = (event: Event) => {
      const detail = (event as CustomEvent<{ message?: string; tone?: 'success' | 'error' }>).detail;
      const id = Date.now() + Math.random();
      setToasts((current) => [...current, { id, message: detail?.message ?? 'Done', tone: detail?.tone === 'error' ? 'error' : 'success' }]);
      window.setTimeout(() => setToasts((current) => current.filter((toast) => toast.id !== id)), 4500);
    };
    window.addEventListener('firstgear:toast', listener);
    return () => window.removeEventListener('firstgear:toast', listener);
  }, []);
  return <div className="toast-viewport" aria-live="polite">{toasts.map((toast) => <div className={`toast-message ${toast.tone}`} key={toast.id}>{toast.tone === 'error' ? <CircleX /> : <CircleCheck />}<span>{toast.message}</span><button type="button" aria-label="Dismiss" onClick={() => setToasts((current) => current.filter((item) => item.id !== toast.id))}><X /></button></div>)}</div>;
}
