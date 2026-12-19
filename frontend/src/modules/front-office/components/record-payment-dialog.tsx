import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { recordPayment } from '../services/front-office';
import type { Invoice, PaymentMethod } from '../types';
import { FormDialog } from '@/shared/components/form-dialog';
import { Money } from '@/shared/components/money';
import { useApiError } from '@/shared/api/use-api-error';

type RecordPaymentDialogProps = { invoice: Invoice; open: boolean; onOpenChange: (open: boolean) => void };

export function RecordPaymentDialog({ invoice, open, onOpenChange }: RecordPaymentDialogProps) {
  const queryClient = useQueryClient();
  const { report } = useApiError();
  const remaining = Math.max(0, invoice.total - invoice.paid);
  const [paymentError, setPaymentError] = useState('');
  const mutation = useMutation({
    mutationFn: ({ amount, method, reference }: { amount: number; method: PaymentMethod; reference?: string }) => recordPayment(invoice.id, amount, method, reference),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['invoices'] }),
        queryClient.invalidateQueries({ queryKey: ['invoice', invoice.id] }),
        queryClient.invalidateQueries({ queryKey: ['dues'] }),
        queryClient.invalidateQueries({ queryKey: ['learner', invoice.learnerId] }),
        queryClient.invalidateQueries({ queryKey: ['front-office-summary'] }),
      ]);
      onOpenChange(false);
      setPaymentError('');
      window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: 'Payment recorded.' } }));
    },
    onError: (error) => { setPaymentError(error instanceof Error ? error.message : 'Payment could not be recorded.'); report(error); },
  });

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPaymentError('');
    const form = new FormData(event.currentTarget);
    await mutation.mutateAsync({ amount: Number(form.get('amount')), method: String(form.get('method')) as PaymentMethod, reference: String(form.get('reference') ?? '').trim() || undefined });
  }

  return <FormDialog open={open} onOpenChange={onOpenChange} title="Record a payment" description={`Invoice ${invoice.number} · ${invoice.learnerName}`} submitLabel="Save payment" submitting={mutation.isPending} onSubmit={(event) => void submit(event)}>
    <div className="payment-summary"><span>Remaining balance</span><strong><Money amount={remaining} /></strong></div>
    <div className="form-grid">
      <label className="form-field full">Amount<input className="form-control" name="amount" type="number" min="0.01" max={remaining.toFixed(2)} step="0.01" defaultValue={remaining.toFixed(2)} required /></label>
      <label className="form-field">Method<select className="form-control" name="method"><option>UPI</option><option>Cash</option><option>Card</option></select></label>
      <label className="form-field">Reference <span className="field-hint">Optional</span><input className="form-control" name="reference" placeholder="UPI ref or receipt no." /></label>
    </div>
    {paymentError && <p className="field-error payment-error">{paymentError}</p>}
  </FormDialog>;
}
