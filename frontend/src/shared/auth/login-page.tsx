import { RecoveryButton } from './account-menu';
import { useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { ArrowRight, CalendarDays, CarFront, CreditCard, ShieldCheck, UsersRound } from 'lucide-react';
import { home, useAuth } from './auth-context';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import { PasswordInput } from '@/shared/components/password-input';
import './login-depth.css';

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  return <main className="login-page">
    <div className="login-artwork" aria-hidden="true" />
    <header className="login-header"><Link to="/" aria-label="FirstGear home"><FirstGearBrand /></Link><span>YOUR JOURNEY. OUR DRIVE.</span><Link className="login-home-link" to="/">Back to home <ArrowRight size={14} /></Link></header>
    <div className="login-grid">
      <section className="login-story">
        <p className="eyebrow">BUILT FOR THE ROAD AHEAD</p>
        <h1>First<span>Gear</span></h1>
        <h2>Your school.<br />One connected workspace.</h2>
        <p>From a learner’s first enquiry to their licence. Keep every lesson, every milestone and every payment moving together.</p>
        <div className="login-road" aria-hidden="true"><div className="road-orbit" /><span className="login-road-platform" /><CarFront /><span className="login-road-label">LET’S GET MOVING</span></div>
        <div className="login-features"><span><CalendarDays />Smart scheduling</span><span><UsersRound />Learner journeys</span><span><CreditCard />Clear payments</span></div>
      </section>
      <section className="login-card">
        <span className="login-kicker"><span />YOUR FIRSTGEAR WORKSPACE</span>
        <h2>Welcome back.</h2><p>Sign in and put your day in motion.</p>
        {location.state?.activationSuccess && <p className="activation-login-success" role="status"><ShieldCheck size={16} />Your account is active. Sign in with your new password.</p>}
        <form onSubmit={async event => {
          event.preventDefault();
          if (submitting.current) return;
          submitting.current = true;
          const data = new FormData(event.currentTarget);
          setBusy(true); setError('');
          try { const user = await login(String(data.get('email')), String(data.get('password'))); navigate(home(user.role), { replace: true }); }
          catch (e) {
            if (axios.isAxiosError(e) && !e.response) {
              setError('Unable to reach the sign-in service. Check your connection and try again.');
            } else if (axios.isAxiosError(e) && e.response?.status === 401) {
              setError('Unable to sign in. Check your email and password and try again.');
            } else {
              setError('Sign-in failed. Please try again.');
            }
          } finally { submitting.current = false; setBusy(false); }
        }}>
          <label className="form-field">Email address<input className="form-control" name="email" type="email" placeholder="you@firstgear.school" autoComplete="username" required /></label>
          <div className="form-field"><label htmlFor="login-password">Password</label><PasswordInput id="login-password" className="form-control" name="password" placeholder="Enter your password" autoComplete="current-password" required /></div>
          {error && <p className="login-error" role="alert">{error}</p>}
          <button className="primary-button login-submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}<ArrowRight /></button>
        </form>
        <RecoveryButton/>
        <p className="login-support">Need access? Contact your school administrator.</p>
        <div className="login-trust"><ShieldCheck />One school. A connected team.</div>
      </section>
    </div>
    <footer className="login-footer">FIRSTGEAR <span>Driving school management, in a higher gear.</span></footer>
  </main>;
}
