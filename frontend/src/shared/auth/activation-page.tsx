import { useState, type FormEvent } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import axios from 'axios';
import { ArrowRight, KeyRound, ShieldCheck } from 'lucide-react';
import { apiClient } from '@/shared/api/api-client';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import { PasswordInput } from '@/shared/components/password-input';

export function ActivationPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get('token') ?? '';
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [passwordMismatch, setPasswordMismatch] = useState(false);

  async function activate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = String(data.get('email')).trim().toLowerCase();
    const password = String(data.get('password'));
    const confirmation = String(data.get('confirmPassword'));
    if (password !== confirmation) { setPasswordMismatch(true); setError('Passwords do not match.'); return; }
    if (!token) { setError('This activation link is missing its token. Ask your school to issue a new link.'); return; }
    setBusy(true); setError(''); setPasswordMismatch(false);
    try {
      await apiClient.post('/auth/activate', { email, token, password });
      navigate('/login', { replace: true, state: { activationSuccess: true } });
    } catch (reason) {
      if (axios.isAxiosError(reason) && reason.response?.status === 404) {
        setError('This activation link has expired, was replaced, or has already been used. Ask Staff to issue a new link.');
      } else if (axios.isAxiosError(reason) && reason.response?.status === 422) {
        setError('Choose a password with at least 12 characters and no more than 72 UTF-8 bytes.');
      } else if (axios.isAxiosError(reason) && reason.response?.status === 409) {
        setError('The email does not match this invitation, or the link was already used. Check the invited email or ask for a new link.');
      } else if (axios.isAxiosError(reason) && !reason.response) {
        setError('The activation service could not be reached. Your link has not been used; try again.');
      } else setError('Activation could not be completed. Please try again or request a new link.');
    } finally { setBusy(false); }
  }

  return <main className="login-page activation-page"><div className="login-artwork" aria-hidden="true" /><header className="login-header"><Link to="/" aria-label="FirstGear home"><FirstGearBrand /></Link><span>YOUR JOURNEY. OUR DRIVE.</span><Link className="login-home-link" to="/">Back to home <ArrowRight size={14} /></Link></header><section className="activation-public-page"><div className="activation-brand"><span className="login-kicker"><span /> SECURE ACCOUNT ACTIVATION</span><KeyRound color="#ffad70" /></div><h1>Create your password.</h1><p>This one-time link activates your FirstGear account. Choose a password only you know.</p>{!token && <p className="public-error" role="alert">Activation token not found in this link. Contact your school for a new invitation.</p>}<form onSubmit={event => void activate(event)}>
    <label className="form-field">Email address used for this invitation<input className="form-control" name="email" type="email" autoComplete="email" maxLength={160} required disabled={!token || busy} /></label>
    <div className="form-field"><label htmlFor="activation-password">New password</label><PasswordInput id="activation-password" className="form-control" name="password" autoComplete="new-password" minLength={12} maxLength={72} required disabled={!token || busy} aria-invalid={passwordMismatch || undefined} /><span className="field-hint">Use at least 12 characters. Maximum 72 UTF-8 bytes.</span></div>
    <div className="form-field"><label htmlFor="activation-confirm-password">Confirm password</label><PasswordInput id="activation-confirm-password" className="form-control" name="confirmPassword" autoComplete="new-password" minLength={12} maxLength={72} required disabled={!token || busy} aria-invalid={passwordMismatch || undefined} /></div>
    {error && <p className="public-error" role="alert">{error}</p>}
    <button className="primary-button" type="submit" disabled={!token || busy}>{busy ? 'Activating account…' : 'Activate account'}<ArrowRight /></button>
  </form><p className="activation-privacy"><ShieldCheck size={16} />Your password is stored securely. The activation link works once and expires after 24 hours.</p></section></main>;
}
