import { useState } from 'react';
import { ArrowLeft, CarFront, RotateCcw, ShieldCheck, Trophy } from 'lucide-react';
import { apiClient } from '@/shared/api/api-client';
import { ParkingScene } from './parking-scene';
import { START, type ParkingTelemetry } from './parking-physics';
import './parking-practice.css';

type Result = { id: number; score: number; passed: boolean; collisions: number; elapsed_seconds: number; advice: string };
type Submission = ParkingTelemetry & { attempt_key: string };
const initial: ParkingTelemetry = { ...START, speed_kmh: 0, held_seconds: 0, collisions: 0, elapsed_seconds: 0 };

export function ParkingPractice({ preview }: { preview: boolean }) {
  const [started,setStarted] = useState(false);
  const [round,setRound] = useState(0);
  const [key,setKey] = useState(()=>crypto.randomUUID());
  const [telemetry,setTelemetry] = useState(initial);
  const [submission,setSubmission] = useState<Submission | null>(null);
  const [result,setResult] = useState<Result | null>(null);
  const [saving,setSaving] = useState(false);
  const [error,setError] = useState('');
  function reset(start = true) {
    setStarted(start); setRound(value=>value+1); setKey(crypto.randomUUID());
    setTelemetry(initial); setSubmission(null); setResult(null); setError('');
  }
  async function save(payload: Submission) {
    setSaving(true); setError('');
    try {
      const { data } = await apiClient.post<Result>('/game/parking-attempts', payload);
      setResult(data);
    } catch {
      setError('Your parking result could not be saved. Keep this screen open and retry.');
    } finally { setSaving(false); }
  }
  function complete(value: ParkingTelemetry) {
    const payload = { ...value, attempt_key: key };
    setTelemetry(value); setSubmission(payload);
    if (preview) setResult({ id: 0, score: Math.max(0,100-value.collisions*10), passed: true,
      collisions: value.collisions, elapsed_seconds: value.elapsed_seconds,
      advice: value.collisions ? 'Try a slower approach to avoid cone and boundary contacts.' : 'Good positioning. Repeat the entry to build consistent control.' });
    else void save(payload);
  }
  if (!started) return <section className="parking-intro">
    <span className="game-kicker"><CarFront /> STAGE 02 · CAR PRACTICE</span>
    <h2>Find your space.<br/><em>Park with confidence.</em></h2>
    <p>Steer into the highlighted bay, straighten the car, and bring it to a complete stop.</p>
    <div className="parking-instructions">
      <article><strong>01 · Approach slowly</strong><p>Use W to drive forward, S to reverse, and A / D to steer. Touch controls are available too.</p></article>
      <article><strong>02 · Stay inside the lines</strong><p>Keep the entire car inside the bay and within 12° of straight. Forward or reverse parking both count.</p></article>
      <article><strong>03 · Stop and hold</strong><p>Use Space to brake. Stay below 0.5 km/h for two seconds. Each cone or boundary contact costs 10 points.</p></article>
    </div>
    <div className="rr-step-footer"><span><ShieldCheck/> Practice exercise · no time limit</span><button className="primary-button" onClick={()=>setStarted(true)}>Start parking <CarFront/></button></div>
  </section>;
  return <section className="parking-practice" aria-label="Parking practice">
    <div className="parking-toolbar"><button className="rr-step-back" disabled={saving} onClick={()=>reset(false)}><ArrowLeft/> Instructions</button><h2>Bay parking</h2><button className="rr-step-back" disabled={saving} onClick={()=>reset()}><RotateCcw/> Restart attempt</button></div>
    {!submission ? <>
      <div className="parking-metrics">
        <div><small>SPEED</small><strong>{telemetry.speed_kmh.toFixed(1)} <span>km/h</span></strong></div>
        <div><small>CONTACTS</small><strong>{telemetry.collisions}</strong></div>
        <div><small>PRACTICE POINTS</small><strong>{Math.max(0,100-telemetry.collisions*10)}</strong></div>
        <div><small>HOLD IN BAY</small><strong>{Math.min(2,telemetry.held_seconds).toFixed(1)} <span>/ 2s</span></strong></div>
      </div>
      <p className="parking-objective">{telemetry.held_seconds > 0 ? 'Good position — hold the brake until the two seconds are complete.' : 'Guide the whole car into the orange bay, straighten up, then brake.'}</p>
      <ParkingScene key={round} onUpdate={setTelemetry} onComplete={complete}/>
      <p className="parking-key-guide">W / ↑ forward · S / ↓ reverse · A / D steer · Space brake. Driving pauses when this area loses focus.</p>
    </> : <div className="parking-result" aria-live="polite">
      <Trophy aria-hidden="true"/><h2>{result ? result.passed ? 'Parked and steady.' : 'Keep practising your position.' : 'Parking complete.'}</h2>
      {saving && <p role="status">Saving your parking result…</p>}
      {result && <><strong className="parking-result-score">{result.score}<small> / 100</small></strong><p>{result.advice}</p><p>{result.collisions} contacts · {Math.round(result.elapsed_seconds)} seconds · {preview ? 'Preview — not saved' : 'Result saved'}</p></>}
      {error && <div role="alert"><p>{error}</p><button className="primary-button" disabled={saving} onClick={()=>void save(submission)}>Retry saving result</button></div>}
      <p className="parking-key-guide">This is game practice feedback, not a driving licence assessment.</p>
      <button className="rr-step-back" disabled={saving} onClick={()=>reset()}><RotateCcw/> Practise again</button>
    </div>}
  </section>;
}
