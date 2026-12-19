import { ArrowDownRight, ArrowUpRight, ArrowUpRight as OpenIcon, BadgeIndianRupee, Clock3, Gamepad2, Plus, Search, Sparkles, UserRoundPlus, UsersRound } from 'lucide-react';
import { Link } from 'react-router-dom';
import { formatMoney } from '@/shared/lib/format';

const stats = [
  { label: 'New enquiries', value: '24', change: '+12%', positive: true, detail: 'compared with last month' },
  { label: 'Trials this week', value: '08', change: '3 today', positive: true, detail: 'across all instructors' },
  { label: 'Outstanding dues', value: formatMoney(31500), change: '6 learners', positive: false, detail: 'need a payment follow-up' },
];

const enquiries = [
  { initials: 'AK', name: 'Aisha Khan', course: 'Car learner course', source: 'WhatsApp', status: 'Trial booked', tone: 'orange', time: 'Today, 10:30 AM' },
  { initials: 'RM', name: 'Rohan Mehta', course: 'Two-wheeler course', source: 'Walk-in', status: 'New enquiry', tone: 'blue', time: 'Today, 11:15 AM' },
  { initials: 'SP', name: 'Sara Patel', course: 'Car learner course', source: 'Phone call', status: 'Follow-up due', tone: 'violet', time: 'Yesterday' },
];

export function FrontOfficeHome() {
  return (
    <div className="dashboard-page">
      <section className="welcome-row">
        <div>
          <div className="eyebrow"><Sparkles /> YOUR FRONT OFFICE</div>
          <h1>Good morning, <span>Admin</span></h1>
          <p className="page-subtitle">A clear view of enquiries, learners and payments at First Gear.</p>
        </div>
        <Link className="primary-button" to="/enquiries"><Plus /> Add enquiry</Link>
      </section>

      <section className="stat-grid" aria-label="Front office summary">
        {stats.map((stat) => (
          <article className="stat-card" key={stat.label}>
            <div className="stat-card-top"><span>{stat.label}</span><span className="stat-icon"><UsersRound /></span></div>
            <div className="stat-value">{stat.value}</div>
            <div className="stat-foot"><span className={`stat-change${stat.positive ? ' positive' : ''}`}>{stat.positive ? <ArrowUpRight /> : <ArrowDownRight />}{stat.change}</span><span>{stat.detail}</span></div>
          </article>
        ))}
      </section>

      <section className="content-grid">
        <article className="panel enquiries-panel">
          <div className="panel-heading">
            <div><h2>Recent enquiries</h2><p>Keep every learner journey moving.</p></div>
            <Link to="/enquiries" className="text-link">View all <OpenIcon /></Link>
          </div>
          <div className="table-tools"><label className="search-field"><Search /><input aria-label="Search enquiries" placeholder="Search enquiries" /></label><button className="filter-button" type="button">This week <Clock3 /></button></div>
          <div className="enquiry-list">
            {enquiries.map((item) => (
              <div className="enquiry-row" key={item.name}>
                <span className={`person-avatar ${item.tone}`}>{item.initials}</span>
                <div className="person-info"><strong>{item.name}</strong><span>{item.course}</span></div>
                <span className="source-tag">{item.source}</span>
                <span className={`status-pill ${item.tone}`}>{item.status}</span>
                <span className="row-time">{item.time}</span>
                <button className="row-more" aria-label={`Open ${item.name}`} type="button"><OpenIcon /></button>
              </div>
            ))}
          </div>
          <div className="panel-footnote">Sample preview data <span>·</span> Connect the CRM API in the next step</div>
        </article>

        <aside className="panel action-panel">
          <div className="panel-heading"><div><h2>Quick actions</h2><p>Common front office tasks</p></div></div>
          <Link className="action-link" to="/enquiries"><span className="action-icon action-orange"><UserRoundPlus /></span><span><strong>Record an enquiry</strong><small>Add a new learner lead</small></span><OpenIcon /></Link>
          <Link className="action-link" to="/learners"><span className="action-icon action-blue"><UsersRound /></span><span><strong>Find a learner</strong><small>View learner records</small></span><OpenIcon /></Link>
          <Link className="action-link" to="/billing"><span className="action-icon action-green"><BadgeIndianRupee /></span><span><strong>Review payments</strong><small>Invoices and outstanding dues</small></span><OpenIcon /></Link>
          <Link className="action-link" to="/m/road-rush"><span className="action-icon action-orange"><Gamepad2 /></span><span><strong>Open Road Rush</strong><small>Preview the learner practice game</small></span><OpenIcon /></Link>
          <div className="action-tip"><span className="tip-dot" /><span>New enquiries are easiest to follow up when a next action is recorded.</span></div>
        </aside>
      </section>
    </div>
  );
}
