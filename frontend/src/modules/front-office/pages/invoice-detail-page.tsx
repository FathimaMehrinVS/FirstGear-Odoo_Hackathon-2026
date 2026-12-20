import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, Printer } from 'lucide-react';
import { getInvoice } from '../services/front-office';
import { RecordPaymentDialog } from '../components/record-payment-dialog';
import { ErrorCard } from '@/shared/components/error-card';
import { Money } from '@/shared/components/money';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { formatDateTime } from '@/shared/lib/format';
import { useAuth } from '@/shared/auth/auth-context';

export function InvoiceDetailPage() {
  const { user } = useAuth();
  const { id = '' } = useParams();
  const invoiceId = Number(id);
  const [paymentOpen, setPaymentOpen] = useState(false);
  const query = useQuery({ queryKey: ['invoice', invoiceId], queryFn: () => getInvoice(invoiceId), enabled: Number.isFinite(invoiceId) });
  const invoice = query.data;
  if (query.isLoading) return <div className="loading-row">Loading invoice…</div>;
  if (query.isError || !invoice) return <ErrorCard title="Invoice unavailable" message="This invoice could not be found or loaded." onRetry={() => void query.refetch()} />;
  const balance = invoice.total - invoice.paid;

  return <div className="invoice-page">
    <div className="back-row no-print"><Link className="back-link" to="/billing"><ArrowLeft /> Billing</Link></div>
    <PageHeader eyebrow={user?.role === 'owner' ? 'FINANCE OVERVIEW' : 'BILLING'} title={invoice.number} description={`Issued ${formatDateTime(invoice.issuedAt)}`} action={<div className="invoice-actions"><button className="secondary-button" type="button" onClick={() => window.print()}><Printer /> Print invoice</button>{user?.role === 'staff' && balance > 0 && invoice.status !== 'void' && <button className="primary-button" type="button" onClick={() => setPaymentOpen(true)}>Record payment</button>}</div>} />
    <article className="panel invoice-sheet">
      <div className="invoice-brand-row"><div className="invoice-brand"><span className="brand-mark">F</span><span><strong>First Gear</strong><small>DRIVING SCHOOL</small></span></div><div className="invoice-label"><strong>TAX INVOICE</strong><StatusBadge status={invoice.status} /></div></div>
      <div className="invoice-meta"><div><span>Bill to</span><strong>{invoice.learnerName}</strong><Link to={`/learners/${invoice.learnerId}`}>Learner #{invoice.learnerId}</Link></div><div><span>Invoice number</span><strong>{invoice.number}</strong><span>{invoice.dueAt ? `Due ${formatDateTime(invoice.dueAt)}` : 'No due date set'}</span></div></div>
      <div className="invoice-detail-table"><div className="invoice-table-head"><span>Description</span><span>Amount</span></div><div className="invoice-line"><span>{invoice.learnerName} · Course fee</span><strong><Money amount={invoice.courseFee} /></strong></div><div className="invoice-line"><span>CGST · 9%</span><strong><Money amount={invoice.cgst} /></strong></div><div className="invoice-line"><span>SGST · 9%</span><strong><Money amount={invoice.sgst} /></strong></div>{invoice.governmentFee > 0 && <div className="invoice-line government-line"><span>Government fee · pass-through, 0% GST</span><strong><Money amount={invoice.governmentFee} /></strong></div>}<div className="invoice-line invoice-total-row"><span>Total</span><strong className="invoice-total"><Money amount={invoice.total} /></strong></div><div className="invoice-line"><span>Payments recorded</span><strong><Money amount={invoice.paid} /></strong></div><div className="invoice-line invoice-balance-row"><span>Balance due</span><strong className="invoice-total"><Money amount={balance} /></strong></div></div>
      <div className="invoice-note">Payments shown here are recorded by the school. No payment is processed by this demo.</div>
    </article>
    {user?.role === 'staff' && paymentOpen && <RecordPaymentDialog invoice={invoice} open={paymentOpen} onOpenChange={setPaymentOpen} />}
  </div>;
}
