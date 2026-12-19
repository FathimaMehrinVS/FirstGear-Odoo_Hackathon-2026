import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Bell, Bike, CalendarDays, CarFront, ChartNoAxesColumnIncreasing, Coins, FileText, Gamepad2, Home, Menu, UsersRound, X } from 'lucide-react';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import './landing.css';

type Showroom = { replay: () => void; dispose: () => void };

export function LandingPage() {
  const host = useRef<HTMLDivElement>(null);
  const showroom = useRef<Showroom | null>(null);
  const [sceneState, setSceneState] = useState<'loading' | 'ready' | 'unavailable'>('loading');
  const [menuOpen, setMenuOpen] = useState(false);
  useEffect(() => {
    let cancelled = false;
    void import('./showroom-scene').then(({ createShowroom }) => {
      if (cancelled || !host.current) return;
      let failed = false;
      showroom.current = createShowroom(host.current, () => { failed = true; if (!cancelled) setSceneState('unavailable'); });
      if (!failed) setSceneState('ready');
    }).catch(() => { if (!cancelled) setSceneState('unavailable'); });
    return () => { cancelled = true; showroom.current?.dispose(); showroom.current = null; };
  }, []);
  useEffect(() => {
    if (!menuOpen) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setMenuOpen(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [menuOpen]);

  const sideItems = [
    { icon: Home, label: 'Home', active: true, href: '#home' },
    { icon: UsersRound, label: 'Learners', href: '/login' },
    { icon: CalendarDays, label: 'Lessons', href: '/login' },
    { icon: CarFront, label: 'Vehicles', href: '/login' },
    { icon: Coins, label: 'Fees', href: '/login' },
    { icon: FileText, label: 'Licence', href: '/login' },
    { icon: ChartNoAxesColumnIncreasing, label: 'Progress', href: '/login' },
  ];
  const bottomItems = [
    { icon: Gamepad2, label: 'Simulator', active: true, to: '/m/road-rush' },
    { icon: FileText, label: 'Lessons', to: '/login' },
    { icon: ChartNoAxesColumnIncreasing, label: 'Progress', to: '/login' },
    { icon: CarFront, label: 'Vehicles', to: '/login' },
    { icon: FileText, label: 'RTO', to: '/login' },
  ];

  return <div className="fg-landing" id="home">
    <a className="landing-skip" href="#learner-dashboard">Skip to learner dashboard</a>
    <header className="landing-header">
      <Link to="/" aria-label="FirstGear home"><FirstGearBrand /><span className="landing-brand-subtitle">Driving School</span></Link>
      <div className="landing-header-actions"><button className="landing-notifications" type="button" aria-label="Notifications"><Bell /><i /></button><Link className="landing-profile" to="/login" aria-label="Sign in to FirstGear"><span className="landing-profile-avatar" /><span className="landing-profile-chevron" /></Link></div>
      <button className="landing-menu-toggle" type="button" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={menuOpen} aria-controls="learner-navigation" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X /> : <Menu />}</button>
    </header>
    <aside id="learner-navigation" className={`landing-side-rail${menuOpen ? ' is-open' : ''}`} aria-label="Learner dashboard navigation">
      <nav>{sideItems.map(({ icon: Icon, label, active, href }) => href.startsWith('#') ? <a key={label} className={active ? 'active' : ''} href={href} aria-label={label} title={label} onClick={() => setMenuOpen(false)}><Icon /></a> : <Link key={label} to={href} aria-label={`${label} · sign in`} title={label} onClick={() => setMenuOpen(false)}><Icon /></Link>)}</nav>
    </aside>
    <main id="learner-dashboard" className="learner-dashboard">
      <div className="showroom-backdrop" aria-hidden="true"><div className="showroom-mountains" /><div className="showroom-window-frame" /><div className="showroom-ceiling-glow" /><div className="showroom-plant showroom-plant-left" /><div className="showroom-plant showroom-plant-right" /></div>
      <div className="landing-showroom" role="img" aria-label="A white FirstGear learner car and an orange scooter drive onto an illuminated three-dimensional showroom platform">
        <div ref={host} className="landing-canvas" />
        {sceneState !== 'ready' && <div className="landing-scene-fallback"><CarFront aria-hidden="true" /><Bike aria-hidden="true" /><span>{sceneState === 'loading' ? 'Opening the showroom…' : 'Your next journey starts here.'}</span></div>}
      </div>
      <section className="learner-greeting"><h1>Good morning,<br /><em>Aisha</em></h1><p>Continue your learning journey.</p><Link className="landing-continue-link" to="/login">View my journey <ArrowRight size={17} /></Link></section>
      <section className="learner-summary" aria-label="Learner dashboard summary">
        <Link className="glass-card progress-card" to="/login"><div className="glass-card-heading"><div><h2>Course Progress</h2><p>Car Learner Course</p></div><span className="card-arrow"><ArrowRight /></span></div><div className="progress-card-content"><div className="progress-ring"><div><strong>72%</strong></div></div><div className="progress-count"><strong>14 <span>/ 20</span></strong><small>Lessons Completed</small></div></div></Link>
        <div className="summary-card-row"><Link className="glass-card compact-card" to="/login"><CalendarDays className="summary-icon" /><div><h2>Next Lesson</h2><p>Today, 07:45 AM</p></div><span className="card-arrow"><ArrowRight /></span></Link><Link className="glass-card compact-card" to="/login"><Coins className="summary-icon coins-icon" /><div><h2>Fees</h2><strong>₹31,500</strong><p>Pending</p></div><span className="card-arrow"><ArrowRight /></span></Link></div>
        <Link className="glass-card licence-card" to="/login"><FileText className="summary-icon" /><div><h2>RTO &amp; Licence</h2><p>Learner’s Test&nbsp; · &nbsp;28 Apr 2025</p></div><span className="card-arrow"><ArrowRight /></span></Link>
      </section>
      <nav className="learner-bottom-nav" aria-label="Learner sections">{bottomItems.map(({ icon: Icon, label, active, to }) => <Link key={label} to={to} className={active ? 'active' : ''}><Icon /><span>{label}</span></Link>)}</nav>
    </main>
  </div>;
}
