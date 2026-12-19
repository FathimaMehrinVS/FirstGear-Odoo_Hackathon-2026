import type { FormEvent, ReactNode } from 'react';
import { X } from 'lucide-react';

type FormDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  submitLabel?: string;
  submitting?: boolean;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void | Promise<void>;
  children: ReactNode;
};

export function FormDialog({ open, onOpenChange, title, description, submitLabel = 'Save', submitting = false, onSubmit, children }: FormDialogProps) {
  if (!open) return null;
  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onOpenChange(false); }}>
      <section className="form-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
        <header className="dialog-header"><div><h2 id="dialog-title">{title}</h2>{description && <p>{description}</p>}</div><button className="icon-button" aria-label="Close dialog" type="button" onClick={() => onOpenChange(false)}><X /></button></header>
        <form onSubmit={onSubmit}><div className="dialog-body">{children}</div><footer className="dialog-footer"><button className="secondary-button" type="button" onClick={() => onOpenChange(false)}>Cancel</button><button className="primary-button" type="submit" disabled={submitting}>{submitting ? 'Saving…' : submitLabel}</button></footer></form>
      </section>
    </div>
  );
}
