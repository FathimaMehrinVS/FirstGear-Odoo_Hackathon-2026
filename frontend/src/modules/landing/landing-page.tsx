import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDown, ArrowRight, CalendarDays, CarFront, ChartNoAxesColumnIncreasing, Check, ChevronRight, CirclePlay, CreditCard, Gauge, GraduationCap, Menu, RotateCcw, ShieldCheck, UsersRound, X } from 'lucide-react';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import './landing.css';

type Showroom = { replay: () => void; dispose: () => void };
const features = [
  { icon: CalendarDays, label: 'Smart scheduling', text: 'Bring instructors, vehicles and lessons together in one school calendar.' },
  { icon: ChartNoAxesColumnIncreasing, label: 'Track progress', text: 'Keep a clear view of each learner’s journey, from first lesson to road ready.' },
  { icon: CarFront, label: 'Fleet management', text: 'Give your team one place to coordinate the vehicles that keep lessons moving.' },
  { icon: ShieldCheck, label: 'Licence & RTO', text: 'Connect the training journey with the next steps towards a driving licence.' },
  { icon: CreditCard, label: 'Billing & revenue', text: 'Keep enrolments, invoices, payments and outstanding dues connected.' },
];
const steps = [
  ['01', 'A first hello.', 'Capture an enquiry, arrange a trial and help a new learner find the right course.'],
  ['02', 'Confidence in motion.', 'Coordinate lessons and instructors while keeping the learner’s progress in view.'],
  ['03', 'Ready for the road.', 'Bring together course completion, payments and the journey towards a licence.'],
];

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
  return <div className="fg-landing">
    <a className="landing-skip" href="#landing-content">Skip to content</a>
    <header className="landing-header">
      <a href="#home" aria-label="FirstGear home"><FirstGearBrand /></a>
      <button className="landing-menu-toggle" type="button" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={menuOpen} aria-controls="landing-navigation" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X /> : <Menu />}</button>
      <nav id="landing-navigation" className={menuOpen ? 'landing-navigation is-open' : 'landing-navigation'} aria-label="Main navigation">
        {[['Home', 'home'], ['Features', 'features'], ['How it works', 'how-it-works'], ['Modules', 'modules'], ['Team', 'team']].map(([name, id]) => <a key={id} href={`#${id}`} onClick={() => setMenuOpen(false)}>{name}</a>)}
      </nav>
      <div className="landing-header-actions"><Link className="landing-login" to="/login">Login</Link><Link className="landing-cta landing-header-cta" to="/login">Get started <ArrowRight size={17} /></Link></div>
    </header>
    <main id="landing-content">
      <section className="landing-hero" id="home" aria-labelledby="landing-title">
        <div className="landing-sky" aria-hidden="true" /><div className="landing-arch" aria-hidden="true" />
        <div className="landing-hero-copy">
          <span className="landing-eyebrow"><span /> A BETTER WAY TO DRIVE YOUR SCHOOL</span>
          <h1 id="landing-title">First<span>Gear</span></h1>
          <h2>Driving School<br />Management System</h2>
          <p>The all-in-one platform to manage learners, lessons, vehicles, licences and revenue — from enquiry to driving licence.</p>
          <div className="landing-hero-actions"><Link className="landing-cta" to="/login">Get started <ArrowRight size={20} /></Link><a className="landing-outline" href="#how-it-works"><CirclePlay size={20} /> See how it works</a></div>
          <div className="landing-feature-strip">{features.map(({ icon: Icon, label }) => <a href="#features" key={label}><Icon aria-hidden="true" /><span>{label}</span></a>)}</div>
        </div>
        <div className="landing-showroom" role="img" aria-label="A white FirstGear learner car and an orange scooter drive onto an illuminated 3D showroom platform">
          <div ref={host} className="landing-canvas" />
          {sceneState !== 'ready' && <div className="landing-scene-fallback"><CarFront aria-hidden="true" /><span>{sceneState === 'loading' ? 'Opening the showroom…' : 'Your next journey starts here.'}</span></div>}
        </div>
        <div className="landing-scene-caption"><span className="landing-live-dot" /> TWO WHEELS. FOUR WHEELS. ONE JOURNEY.</div>
        {sceneState === 'ready' && <button type="button" className="landing-replay" onClick={() => showroom.current?.replay()}><RotateCcw size={14} /> Replay entrance</button>}
        <a className="landing-scroll" href="#features"><span>Scroll to explore</span><ArrowDown size={17} /></a>
      </section>
      <section className="landing-section landing-features" id="features" aria-labelledby="features-title">
        <div className="landing-section-heading"><div><span className="landing-eyebrow">LESS ADMIN. MORE OPEN ROAD.</span><h2 id="features-title">Everything your school needs.<br /><em>Working together.</em></h2></div><p>Keep the small details connected, so your team can focus on the big milestone: confident drivers.</p></div>
        <div className="landing-feature-grid">{features.map(({ icon: Icon, label, text }, index) => <article key={label}><div className="landing-card-top"><Icon /><span>0{index + 1}</span></div><h3>{label}</h3><p>{text}</p><a href="#modules" aria-label={`Explore ${label}`}><ArrowRight size={19} /></a></article>)}</div>
      </section>
      <section className="landing-section landing-journey" id="how-it-works" aria-labelledby="journey-title">
        <span className="landing-eyebrow">FROM FIRST HELLO TO FIRST SOLO</span><h2 id="journey-title">One journey. <em>No loose ends.</em></h2>
        <div className="landing-steps">{steps.map(([number, title, description]) => <article key={number}><span className="landing-step-number">{number}</span><h3>{title}</h3><p>{description}</p></article>)}</div>
        <Link to="/login" className="landing-text-link">Step into your workspace <ArrowRight size={18} /></Link>
      </section>
      <section className="landing-section" id="modules" aria-labelledby="modules-title">
        <div className="landing-section-heading"><div><span className="landing-eyebrow">YOUR SCHOOL, CONNECTED</span><h2 id="modules-title">A place for <em>every moving part.</em></h2></div></div>
        <div className="landing-module-grid">
          {[{ icon: UsersRound, title: 'Front office & revenue', description: 'Turn first conversations into lasting learner relationships.', items: ['Enquiries & trial bookings', 'Learners & enrolments', 'Invoices & payments'] }, { icon: GraduationCap, title: 'Training & progress', description: 'Make every lesson a step towards confident driving.', items: ['Lesson scheduling', 'Instructor workspaces', 'Learner progress'] }, { icon: Gauge, title: 'Fleet & licensing', description: 'Keep the road ahead organised, from vehicles to licence milestones.', items: ['Vehicle coordination', 'Licence workflows', 'School operations'] }].map(({ icon: Icon, title, description, items }) => <article key={title}><Icon className="landing-module-icon" /><h3>{title}</h3><p>{description}</p><ul>{items.map(item => <li key={item}><Check size={15} />{item}</li>)}</ul></article>)}
        </div>
      </section>
      <section className="landing-section landing-team" id="team" aria-labelledby="team-title"><div><span className="landing-eyebrow">BUILT TO MOVE TOGETHER</span><h2 id="team-title">One school.<br /><em>A connected team.</em></h2><p>Front office, instructors and learners — everyone has a place in FirstGear.</p></div><div className="landing-team-roles"><span><UsersRound />School staff <ChevronRight /></span><span><CarFront />Instructors <ChevronRight /></span><span><GraduationCap />Learners <ChevronRight /></span><Link className="landing-cta" to="/login">Find your workspace <ArrowRight size={18} /></Link></div></section>
      <section className="landing-closing"><span className="landing-eyebrow">THE ROAD AHEAD STARTS HERE</span><h2>Ready to shift into <em>FirstGear?</em></h2><Link className="landing-cta" to="/login">Let’s get moving <ArrowRight size={20} /></Link><p>Have your school account ready to sign in.</p></section>
    </main>
    <footer className="landing-footer"><a href="#home" aria-label="Back to FirstGear home"><FirstGearBrand /></a><p>Driving school management, in a higher gear.</p><Link to="/login">School login <ArrowRight size={15} /></Link></footer>
  </div>;
}
