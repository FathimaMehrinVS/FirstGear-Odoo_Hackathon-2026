import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDown, ArrowRight, ArrowUpRight, Bike, CalendarDays, CarFront, ChartNoAxesColumnIncreasing, Check, Coins, FileText, Menu, Play, ShieldCheck, Sparkles, UsersRound, X } from 'lucide-react';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import './landing.css';

type Showroom = { replay: () => void; dispose: () => void };

const features = [
  { icon: CalendarDays, title: 'Smart scheduling', copy: 'Lessons that fit real life. Find a slot, book it, and get back to your day.' },
  { icon: ChartNoAxesColumnIncreasing, title: 'Progress that clicks', copy: 'See every lesson add up with clear milestones and instructor feedback.' },
  { icon: CarFront, title: 'Ready-to-roll fleet', copy: 'The right vehicle, the right lesson, and one less thing to worry about.' },
  { icon: FileText, title: 'Licence, minus the maze', copy: 'Keep your documents and next steps together from learner permit to test day.' },
  { icon: Coins, title: 'Fees without guesswork', copy: 'Invoices, payments, and what is due, all in one simple view.' },
  { icon: Bike, title: 'Practice with a little play', copy: 'Build road-sign confidence with Road Rush, our bite-size driving game.' },
];

const steps = [
  { number: '01', title: 'Pick your path', copy: 'Choose the course and vehicle that match where you want to go.' },
  { number: '02', title: 'Learn in real life', copy: 'Book lessons, meet your instructor, and build skills one drive at a time.' },
  { number: '03', title: 'Track your glow-up', copy: 'Watch your progress, stay on top of fees, and get ready for your licence.' },
];

export function LandingPage() {
  const host = useRef<HTMLDivElement>(null);
  const showroom = useRef<Showroom | null>(null);
  const [sceneReady, setSceneReady] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void import('./showroom-scene').then(({ createShowroom }) => {
      if (cancelled || !host.current) return;
      showroom.current = createShowroom(host.current, () => { if (!cancelled) setSceneReady(false); });
      if (!cancelled) setSceneReady(true);
    }).catch(() => { if (!cancelled) setSceneReady(false); });
    return () => { cancelled = true; showroom.current?.dispose(); showroom.current = null; };
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setMenuOpen(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [menuOpen]);

  const closeMenu = () => setMenuOpen(false);
  const nav = [
    ['Home', '#home'], ['Features', '#features'], ['How it works', '#how-it-works'],
    ['Modules', '#modules'], ['About', '#about'], ['Contact', '#contact'],
  ];

  return <div className="fg-landing" id="home">
    <a className="landing-skip" href="#features">Skip to features</a>
    <section className="landing-hero" aria-labelledby="landing-title">
      <div className="hero-atmosphere" aria-hidden="true" />
      <div className="landing-showroom" aria-hidden="true">
        <div ref={host} className="landing-canvas" />
        {!sceneReady && <div className="landing-scene-fallback"><CarFront /><Bike /></div>}
      </div>
      <header className="landing-header">
        <Link className="landing-logo" to="/" aria-label="First Gear home"><FirstGearBrand /></Link>
        <nav className={`landing-nav${menuOpen ? ' is-open' : ''}`} aria-label="Main navigation">
          {nav.map(([label, href], index) => <a key={href} className={index === 0 ? 'is-active' : ''} href={href} onClick={closeMenu}>{label}</a>)}
        </nav>
        <div className="landing-header-actions">
          <Link className="landing-login" to="/login">Log in</Link>
          <Link className="landing-header-cta" to="/login">Get started <ArrowUpRight size={15} /></Link>
        </div>
        <button className="landing-menu-toggle" type="button" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={menuOpen} onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X /> : <Menu />}</button>
      </header>
      <div className="hero-copy">
        <div className="hero-eyebrow"><span className="eyebrow-dot" /> DRIVING SCHOOL, REIMAGINED</div>
        <h1 id="landing-title">Learn. Drive.<br /><em>Excel.</em></h1>
        <p>Your whole driving journey, in one place.<br className="desktop-break" /> From your first lesson to your licence day.</p>
        <div className="hero-actions">
          <Link className="hero-primary" to="/login">Get started <ArrowRight size={19} /></Link>
          <button className="hero-secondary" type="button" onClick={() => showroom.current?.replay()}><span><Play size={14} fill="currentColor" /></span> Take a look around</button>
        </div>
        <div className="hero-proof"><div className="proof-avatars" aria-hidden="true"><span>A</span><span>R</span><span>M</span><span>+</span></div><p><strong>Good drives start here.</strong><br />Built for learners, instructors &amp; the people behind the scenes.</p></div>
      </div>
      <div className="hero-scene-label"><span className="scene-live-dot" /> YOUR NEXT CHAPTER STARTS HERE</div>
      <div className="hero-bottom">
        <a className="scroll-cue" href="#features"><span><ArrowDown size={17} /></span> Scroll to explore</a>
        <div className="hero-stats" aria-label="First Gear highlights">
          <div><UsersRound /><strong>One place</strong><small>for your whole journey</small></div>
          <div><Sparkles /><strong>Less admin</strong><small>more road time</small></div>
          <div><ShieldCheck /><strong>Clear progress</strong><small>every step of the way</small></div>
        </div>
      </div>
      <div className="hero-scroll-line" aria-hidden="true" />
    </section>

    <section className="landing-section features-section" id="features">
      <div className="section-heading">
        <div><span className="section-kicker">THE GOOD STUFF</span><h2>All the moving parts.<br /><em>One smooth ride.</em></h2></div>
        <p>Learning to drive is a big deal. Managing it shouldn’t be. First Gear keeps your lessons, progress, and next steps feeling easy.</p>
      </div>
      <div className="feature-grid">{features.map(({ icon: Icon, title, copy }, index) => <article className="feature-card" key={title}><div className="feature-card-top"><span className="feature-icon"><Icon /></span><span className="feature-index">0{index + 1}</span></div><h3>{title}</h3><p>{copy}</p><span className="feature-card-glow" aria-hidden="true" /></article>)}</div>
    </section>

    <section className="landing-section process-section" id="how-it-works">
      <div className="process-visual"><div className="process-orbit orbit-one" /><div className="process-orbit orbit-two" /><div className="process-core"><span className="core-mark">F</span><span>YOUR DRIVE<br />YOUR PACE</span></div><div className="process-chip chip-top"><Check /> lesson booked</div><div className="process-chip chip-bottom"><ChartNoAxesColumnIncreasing /> progress unlocked</div></div>
      <div className="process-copy"><span className="section-kicker">FROM “LET’S GO” TO LICENCED</span><h2>Three steps.<br /><em>Big main-character energy.</em></h2><div className="step-list">{steps.map(step => <article className="step-item" key={step.number}><span>{step.number}</span><div><h3>{step.title}</h3><p>{step.copy}</p></div></article>)}</div><Link className="text-link" to="/login">Start your journey <ArrowRight size={17} /></Link></div>
    </section>

    <section className="landing-section modules-section" id="modules">
      <div className="modules-copy"><span className="section-kicker">BUILT FOR THE WHOLE CREW</span><h2>One school.<br /><em>Everyone in sync.</em></h2><p>From the front desk to the passenger seat, everyone gets a space that makes sense for them.</p><Link className="text-link" to="/login">Explore First Gear <ArrowRight size={17} /></Link></div>
      <div className="module-stack"><article><span className="module-icon orange"><UsersRound /></span><div><small>01 / FRONT OFFICE</small><h3>People &amp; payments</h3><p>Learners, enquiries, enrolments, invoices.</p></div><ArrowUpRight /></article><article><span className="module-icon lilac"><CalendarDays /></span><div><small>02 / TRAINING</small><h3>Lessons &amp; progress</h3><p>Scheduling, instructors, skills, feedback.</p></div><ArrowUpRight /></article><article><span className="module-icon mint"><CarFront /></span><div><small>03 / ON THE ROAD</small><h3>Fleet &amp; compliance</h3><p>Vehicles, licences, safety, insights.</p></div><ArrowUpRight /></article></div>
    </section>

    <section className="landing-section about-section" id="about"><span className="section-kicker">A LITTLE MORE HUMAN</span><h2>Less spreadsheet energy.<br /><em>More “you’ve got this.”</em></h2><p>First Gear brings the driving school experience into one thoughtful space, so learners can focus on learning and teams can focus on people.</p><div className="about-pills"><span><Check /> Made for real learners</span><span><Check /> Clear from day one</span><span><Check /> Ready for the road</span></div></section>

    <footer className="landing-footer" id="contact"><Link className="landing-logo footer-logo" to="/" aria-label="First Gear home"><FirstGearBrand /></Link><p>Ready when you are.</p><Link className="footer-cta" to="/login">Let’s get moving <ArrowRight size={16} /></Link><small>© {new Date().getFullYear()} First Gear · Your driving journey, in good hands.</small></footer>
  </div>;
}
