import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { CalendarDays, CarFront, CircleAlert, CreditCard, FileText, ShieldCheck } from 'lucide-react';
import { getParentView } from '../services/front-office';
import type { Invoice } from '../types';
import { ErrorCard } from '@/shared/components/error-card';
import { Money } from '@/shared/components/money';
import { StatusBadge } from '@/shared/components/status-badge';
import { formatDateTime } from '@/shared/lib/format';

export function ParentViewPage() {
  const { token = '' } = useParams();
  const query = useQuery({ queryKey: ['parent', token], queryFn: () => getParentView(token), enabled: Boolean(token) });
  const data = query.data;
  if (query.isLoading) return <div className="parent-page"><div className="loading-row">Loading learner update…</div></div>;
  if (query.isError || !data) return <div className="parent-page"><ErrorCard title="Parent link unavailable" message="This private link may be invalid or expired. Please contact First Gear." /></div>;
  const { learner, invoices, recentProgress } = data;
  const lessonsCompleted = learner.lessonsCompleted ?? 0;
  const lessonsTotal = learner.lessonsTotal ?? 0;
  const balanceDue = learner.balanceDue ?? 0;
  const percent = lessonsTotal ? Math.round(lessonsCompleted / lessonsTotal * 100) : 0;
  const nextInvoice = invoices.find((invoice: Invoice) => invoice.total > invoice.paid);

  return <main className="parent-page">
    <header className="parent-header"><div className="brand"><span className="brand-mark">F</span><span className="brand-copy"><strong>First Gear</strong><small>DRIVING SCHOOL</small></span></div><span className="private-link"><ShieldCheck /> Private parent view</span></header>
    <section className="parent-welcome"><p className="eyebrow">LEARNER UPDATE</p><h1>{learner.fullName}<span>’s progress</span></h1><p>Here is the latest on the learning journey at First Gear.</p></section>
    <section className="parent-hero-grid">
      <article className="parent-panel course-progress-panel"><div className="parent-panel-heading"><div><span>COURSE PROGRESS</span><h2>{learner.course}</h2></div><CarFront /></div><div className="progress-overview"><div className="progress-ring" style={{ background: `conic-gradient(#ff9a60 ${percent}%, rgba(255,255,255,.09) ${percent}% 100%)` }}><div><strong>{percent}%</strong><span>completed</span></div></div><div className="progress-count"><strong>{lessonsCompleted} <span>/ {lessonsTotal}</span></strong><small>lessons completed</small><div className="progress-track"><span style={{ width: `${percent}%` }} /></div></div></div><p className="parent-muted">Your instructor’s lesson notes appear here after each session.</p></article>
      <article className="parent-panel parent-next-panel"><div className="parent-panel-heading"><div><span>NEXT LESSON</span><h2>{learner.nextLesson ? formatDateTime(learner.nextLesson) : 'No lesson booked yet'}</h2></div><CalendarDays /></div><p>Contact the office if you need to change your lesson time.</p></article>
      <article className="parent-panel parent-fee-panel"><div className="parent-panel-heading"><div><span>FEES & PAYMENTS</span><h2><Money amount={balanceDue} /></h2></div><CreditCard /></div><div className="parent-fee-bottom"><StatusBadge status={balanceDue > 0 ? 'pending' : 'paid'} label={balanceDue > 0 ? 'Balance pending' : 'Up to date'} /><span>{nextInvoice ? nextInvoice.number : 'No open invoice'}</span></div></article>
    </section>
    <section className="parent-section-grid">
      <article className="parent-panel"><div className="parent-section-heading"><div><span>RECENT LESSON NOTES</span><h2>Learning progress</h2></div><FileText /></div>{recentProgress.map((item) => <div className="parent-note" key={item.title}><span className="timeline-dot" /><div><strong>{item.title}</strong><p>{item.note}</p><small>{formatDateTime(item.date)}</small></div></div>)}{recentProgress.length === 0 && <p className="parent-muted">Your instructor has not added a note yet.</p>}</article>
      <article className="parent-panel parent-invoice-panel"><div className="parent-section-heading"><div><span>PAYMENT SUMMARY</span><h2>Invoices</h2></div><CircleAlert /></div>{invoices.map((invoice) => <div className="parent-invoice-row" key={invoice.id}><div><strong>{invoice.number}</strong><small>{invoice.dueAt ? `Due ${formatDateTime(invoice.dueAt)}` : 'Due date not set'}</small></div><div><Money amount={invoice.total - invoice.paid} /><StatusBadge status={invoice.status} /></div></div>)}{invoices.length === 0 && <p className="parent-muted">No invoices are available.</p>}</article>
    </section>
    <footer className="parent-footer"><ShieldCheck /> This link is private and view-only. For changes or payment questions, contact the First Gear office.</footer>
  </main>;
}
