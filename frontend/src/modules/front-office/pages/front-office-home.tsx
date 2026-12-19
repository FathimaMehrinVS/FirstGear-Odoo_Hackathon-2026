import { useQuery } from '@tanstack/react-query';
import { BadgeIndianRupee, CalendarDays, CarFront, Clock3, CreditCard, Gamepad2, Plus, Sparkles, UserRoundPlus, UsersRound } from 'lucide-react';
import { Link } from 'react-router-dom';
import { getFrontOfficeSummary } from '../services/front-office';
import type { Enquiry } from '../types';
import { ErrorCard } from '@/shared/components/error-card';
import { Money } from '@/shared/components/money';
import { PageHeader } from '@/shared/components/page-header';
import { StatusBadge } from '@/shared/components/status-badge';
import { formatDateTime, formatMoney } from '@/shared/lib/format';
import { useAuth } from '@/shared/auth/auth-context';

const sourceLabel: Record<Enquiry['source'], string> = { WhatsApp: 'WhatsApp', 'Walk-in': 'Walk-in', 'Phone call': 'Phone call' };

export function FrontOfficeHome() {
  const query = useQuery({ queryKey: ['front-office-summary'], queryFn: getFrontOfficeSummary, refetchInterval: 60_000 });
  const { user } = useAuth();
  const summary = query.data;
  const hour = Number(new Intl.DateTimeFormat('en-IN', { hour: 'numeric', hour12: false, timeZone: 'Asia/Kolkata' }).format(new Date()));
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  const name = user?.full_name.trim().split(/\s+/)[0] ?? 'there';

  if (query.isLoading) return <div className="loading-row">Loading your front office overview…</div>;
  if (query.isError || !summary) return <ErrorCard title="Overview unavailable" message="Front office totals could not be loaded." onRetry={() => void query.refetch()} />;

  return (
    <div className="dashboard-page">
      <section className="welcome-row">
        <div>
          <div className="eyebrow"><Sparkles /> YOUR FRONT OFFICE</div>
          <h1>{greeting}, <span>{name}</span></h1>
          <p className="page-subtitle">A live view of enquiries, lessons and payments at FirstGear.</p>
        </div>
        <Link className="primary-button" to="/enquiries"><Plus /> Add enquiry</Link>
      </section>

      <section className="stat-grid" aria-label="Front office summary">
        <article className="stat-card"><div className="stat-card-top"><span>Enquiries this month</span><span className="stat-icon"><UserRoundPlus /></span></div><div className="stat-value">{summary.enquiriesThisMonth}</div><div className="stat-foot"><span>New learner conversations</span></div></article>
        <article className="stat-card"><div className="stat-card-top"><span>Trials this week</span><span className="stat-icon"><CalendarDays /></span></div><div className="stat-value">{summary.trialsThisWeek}</div><div className="stat-foot"><span>Scheduled trial lessons</span></div></article>
        <article className="stat-card"><div className="stat-card-top"><span>Outstanding dues</span><span className="stat-icon"><BadgeIndianRupee /></span></div><div className="stat-value"><Money amount={summary.outstandingTotal} /></div><div className="stat-foot"><span>{summary.learnersWithDues} learners with a balance</span></div></article>
        <article className="stat-card"><div className="stat-card-top"><span>Collected this month</span><span className="stat-icon"><CreditCard /></span></div><div className="stat-value">{formatMoney(summary.collectedThisMonth)}</div><div className="stat-foot"><span>Payments received</span></div></article>
      </section>

      <section className="content-grid">
        <article className="panel enquiries-panel">
          <div className="panel-heading"><div><h2>Recent enquiries</h2><p>Latest activity from your front office.</p></div><Link to="/enquiries" className="text-link">View all <span aria-hidden="true">→</span></Link></div>
          {summary.recentEnquiries.length ? <div className="enquiry-list">{summary.recentEnquiries.map((item) => <div className="enquiry-row" key={item.id}>
            <span className="person-avatar orange">{item.fullName.split(/\s+/).map((part) => part[0]).slice(0, 2).join('').toUpperCase()}</span>
            <div className="person-info"><strong>{item.fullName}</strong><span>{item.course}</span></div>
            <span className="source-tag">{sourceLabel[item.source]}</span>
            <StatusBadge status={item.status} />
            <span className="row-time">{item.trialAt ? formatDateTime(item.trialAt) : formatDateTime(item.createdAt)}</span>
            <Link className="row-more" to="/enquiries" aria-label={`Open enquiry for ${item.fullName}`}>→</Link>
          </div>)}</div> : <div className="empty-state compact"><strong>No enquiries yet</strong><span>New learner enquiries will appear here.</span></div>}
          <div className="panel-footnote">{summary.recentEnquiries.length} most recent {summary.recentEnquiries.length === 1 ? 'enquiry' : 'enquiries'} · refreshed automatically</div>
        </article>

        <aside className="panel action-panel">
          <div className="panel-heading"><div><h2>Quick actions</h2><p>Common front office tasks</p></div></div>
          <Link className="action-link" to="/enquiries"><span className="action-icon action-orange"><UserRoundPlus /></span><span><strong>Record an enquiry</strong><small>Add a new learner lead</small></span><span aria-hidden="true">→</span></Link>
          <Link className="action-link" to="/learners"><span className="action-icon action-blue"><UsersRound /></span><span><strong>Find a learner</strong><small>View learner records</small></span><span aria-hidden="true">→</span></Link>
          <Link className="action-link" to="/billing"><span className="action-icon action-green"><CreditCard /></span><span><strong>Review payments</strong><small>Invoices and outstanding dues</small></span><span aria-hidden="true">→</span></Link>
          <Link className="action-link" to="/schedule"><span className="action-icon action-orange"><CarFront /></span><span><strong>Open schedule</strong><small>Lessons and instructor bookings</small></span><span aria-hidden="true">→</span></Link>
          <Link className="action-link" to="/m/road-rush"><span className="action-icon action-orange"><Gamepad2 /></span><span><strong>Open Road Rush</strong><small>Learner practice game</small></span><span aria-hidden="true">→</span></Link>
          <div className="action-tip"><span className="tip-dot" /><span><Clock3 /> Trials this week: {summary.trialsThisWeek}</span></div>
        </aside>
      </section>
    </div>
  );
}
