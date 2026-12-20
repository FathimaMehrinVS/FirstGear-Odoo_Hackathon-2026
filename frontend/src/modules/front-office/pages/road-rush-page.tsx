import { lazy, Suspense, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ArrowLeft, CalendarDays, Bike, CarFront, Gamepad2, Trophy, ShieldCheck, MoveRight } from 'lucide-react';
import { MobileLayout } from '@/shared/layouts/mobile-layout';
import { FirstGearBrand } from '@/shared/components/firstgear-brand';
import { apiClient } from '@/shared/api/api-client';
import { RoadRushScene, type RoadRushCheckpoint } from './road-rush-scene';
import './road-rush.css';


const ParkingPractice = lazy(() => import('./parking-practice').then(module => ({ default: module.ParkingPractice })));

const briefingFallback = 'Keep to 30 km/h at the speed checkpoint, stop fully before the STOP line, use the driving controls, and read the feedback at each checkpoint.';
type GameBriefing = { mode: 'groq' | 'rules'; coach_message: string };
type GameReview = {
  mode: 'groq' | 'rules';
  summary: string;
  checks: { checkpoint: 'speed' | 'stop'; passed: boolean; speed_kmh: number; advice: string }[];
};

export function RoadRushPage() {
  const localPreview = import.meta.env.DEV && new URLSearchParams(window.location.search).get('preview') === '1';
  const [practiceMode, setPracticeMode] = useState<'city' | 'parking'>('city');
  const briefing = useQuery({
    queryKey: ['road-rush-briefing'],
    enabled: !localPreview && practiceMode === 'city',
    retry: false,
    queryFn: async () => (await apiClient.get<GameBriefing>('/game/briefing')).data,
  });
  const [lobbyStep, setLobbyStep] = useState<'rules' | 'vehicle'>('rules');
  const [vehicle, setVehicle] = useState<'Car' | 'Two-wheeler' | null>(null);
  const [score, setScore] = useState(0);
  const [lives, setLives] = useState(3);
  const [safeDecisions, setSafeDecisions] = useState(0);
  const [speed, setSpeed] = useState(0);
  const [progress, setProgress] = useState(0);
  const [resumeToken, setResumeToken] = useState(0);
  const [routeStarted, setRouteStarted] = useState(false);
  const [checkpoint, setCheckpoint] = useState<{ type: RoadRushCheckpoint; speed: number; safe: boolean; explanation: string } | null>(null);
  const [finished, setFinished] = useState(false);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [gameError, setGameError] = useState('');
  const [busy, setBusy] = useState(false);
  const review = useQuery({
    queryKey: ['road-rush-review', sessionId],
    enabled: finished && sessionId !== null && !localPreview,
    retry: false,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
    queryFn: async () => (await apiClient.get<GameReview>(`/game/sessions/${sessionId}/review`)).data,
  });
  async function startGame(choice: 'Car' | 'Two-wheeler') {
    if (busy) return;
    setBusy(true); setGameError(''); setScore(0); setLives(3); setSpeed(0); setProgress(0);
    setRouteStarted(false); setCheckpoint(null); setFinished(false); setSessionId(null); setSafeDecisions(0); setResumeToken(0);
    if (localPreview) {
      setVehicle(choice); setBusy(false); return;
    }
    try {
      const { data } = await apiClient.post<{ id: number }>('/game/sessions', {
        vehicle_type: choice === 'Car' ? 'car' : 'two_wheeler', level: 'city',
      });
      setSessionId(data.id);
      setVehicle(choice);
    } catch {
      setVehicle(null);
      setGameError('Road Rush could not start. Sign in as a learner and try again.');
    } finally { setBusy(false); }
  }

  async function handleCheckpoint(type: RoadRushCheckpoint, currentSpeed: number) {
    let safe = type === 'speed' ? currentSpeed <= 30 : currentSpeed <= 1.5;
    let explanation = type === 'speed'
      ? 'Keep your speed at or below the posted limit.'
      : 'A STOP sign requires a complete stop before the line.';
    setBusy(sessionId !== null);
    setGameError('');
    if (sessionId !== null) {
      try {
        const { data } = await apiClient.post<{ passed: boolean; score: number; lives: number; explanation: string }>(`/game/sessions/${sessionId}/checkpoints`, {
          checkpoint: type,
          speed_kmh: currentSpeed,
        });
        safe = data.passed;
        setScore(data.score);
        setLives(data.lives);
        explanation = data.explanation || explanation;
      } catch {
        setGameError('This checkpoint could not be saved. The 3D drive can continue; your session total may be incomplete.');
      }
    } else {
      setScore(value => Math.max(0, value + (safe ? (type === 'speed' ? 50 : 100) : -25)));
      if (!safe) setLives(value => Math.max(0, value - 1));
    }
    if (safe) setSafeDecisions(value => value + 1);
    setCheckpoint({ type, speed: currentSpeed, safe, explanation });
    setBusy(false);
  }

  async function finishRun() {
    if (busy || finished) return;
    setBusy(true); setGameError('');
    if (sessionId !== null) {
      try {
        const { data } = await apiClient.post<{ score: number }>(`/game/sessions/${sessionId}/finish`);
        setScore(data.score);
      } catch {
        setGameError('The final session score could not be saved. Retry saving to see your review.');
        setBusy(false);
        return;
      }
    }
    setFinished(true);
    setRouteStarted(false);
    setBusy(false);
  }

  function restart() {
    setBusy(false); setVehicle(null); setLobbyStep('rules'); setScore(0); setLives(3); setSafeDecisions(0); setSpeed(0); setProgress(0); setResumeToken(0);
    setRouteStarted(false); setCheckpoint(null); setFinished(false); setSessionId(null); setGameError('');
  }

  const trainingPath = localPreview ? '/m/home?preview=1' : '/m/home';
  const gameNav = [
    { label: 'My training', path: trainingPath, icon: CalendarDays },
    { label: 'Road Rush', path: localPreview ? '/m/road-rush?preview=1' : '/m/road-rush', icon: Gamepad2 },
  ];
  return <MobileLayout className="road-rush-shell" navItems={gameNav}><div className="game-page road-rush-page">
    <header className="game-header">
      <Link to={trainingPath} className="rr-brand-link" aria-label="FirstGear — My training"><FirstGearBrand /></Link>
      <div className="rr-header-actions"><Link to={trainingPath} className="game-back"><ArrowLeft aria-hidden="true" /> Back to My Training</Link>{practiceMode === 'city' ? <span className="game-score" aria-label={`${score} safety points`}><Trophy aria-hidden="true" /> {score}<small>points</small></span> : <span className="game-score"><CarFront aria-hidden="true"/><small>Bay parking</small></span>}</div>
    </header>
    <div className="rr-page-heading"><span className="game-title-mark"><Gamepad2 /> LEARNER PRACTICE</span><h1>Road Rush</h1><p>Build safer driving habits, one city run at a time.</p></div>
    {!vehicle && <div className="rr-practice-tabs" role="group" aria-label="Choose a practice exercise">
      <button type="button" aria-pressed={practiceMode === 'city'} onClick={()=>setPracticeMode('city')}><Gamepad2/> City run <small>Signs & speed</small></button>
      <button type="button" aria-pressed={practiceMode === 'parking'} onClick={()=>setPracticeMode('parking')}><CarFront/> Parking practice <small>Car · bay parking</small></button>
    </div>}
    {practiceMode === 'parking' ? <Suspense fallback={<p role="status">Loading parking practice…</p>}><ParkingPractice preview={localPreview}/></Suspense> : <div className="road-rush-content">
      {gameError && <div className="game-disclaimer road-rush-error" role="alert">{gameError}{progress >= 100 && !finished && <button className="primary-button" type="button" disabled={busy} onClick={() => void finishRun()}>Retry saving run</button>}</div>}
      {!vehicle ? <section className="game-card panel game-lobby">
        <div className="rr-stepper" aria-label="Road Rush setup">
          <div className={lobbyStep === 'rules' ? 'is-active' : 'is-done'}><i>{lobbyStep === 'vehicle' ? '✓' : '01'}</i><span>Read the rules</span></div>
          <b />
          <div className={lobbyStep === 'vehicle' ? 'is-active' : ''}><i>02</i><span>Choose a vehicle</span></div>
        </div>
        {lobbyStep === 'rules' ? <div className="rr-lobby-step rr-rules-step">
          <span className="game-kicker"><i /> BEFORE YOU DRIVE</span>
          <h2>Know the road.<br /><em>Then take the wheel.</em></h2>
          <p className="rr-step-description">A quick guide to the two driving checks in this city run.</p>
          <section className="rr-briefing" aria-labelledby="rr-briefing-title">
            <div className="rr-briefing-heading"><span className="rr-briefing-label">YOUR ROAD RUSH COACH</span><span className="rr-briefing-source">{briefing.data?.mode === 'groq' ? 'GROQ COACH' : 'CORE RULES'}</span></div>
            <p id="rr-briefing-title" className="rr-briefing-coach">{briefing.data?.coach_message ?? briefingFallback}</p>
          </section>
          <div className="rr-rule-grid">
            <div><i>01</i><strong>Watch your speed</strong><span>Cross the 30 km/h checkpoint at 30 or below.</span></div>
            <div><i>02</i><strong>Make a full stop</strong><span>Brake before the STOP line and wait for the checkpoint.</span></div>
            <div><i>03</i><strong>Learn as you go</strong><span>Read the feedback before continuing along the route.</span></div>
          </div>
          <div className="rr-step-footer"><span><ShieldCheck /> Safety-first practice · no time limit</span><button className="primary-button" type="button" onClick={() => setLobbyStep('vehicle')}>Choose vehicle <MoveRight /></button></div>
        </div> : <div className="rr-lobby-step rr-vehicle-step">
          <button className="rr-step-back" type="button" onClick={() => setLobbyStep('rules')}><ArrowLeft /> Back to rules</button>
          <span className="game-kicker"><i /> STEP 02 · YOUR RIDE</span>
          <h2>Choose your <em>vehicle.</em></h2>
          <p className="rr-step-description">Pick the vehicle you want to practice with. Your city route is ready.</p>
          <div className="game-choice-row"><button className="game-choice" type="button" disabled={busy} onClick={() => void startGame('Car')}><span className="game-choice-icon"><CarFront /></span><span><strong>{busy ? 'Preparing…' : 'Car learner'}</strong><small>Take the driver’s seat</small></span><MoveRight className="game-choice-arrow" /></button><button className="game-choice" type="button" disabled={busy} onClick={() => void startGame('Two-wheeler')}><span className="game-choice-icon"><Bike /></span><span><strong>{busy ? 'Preparing…' : 'Two-wheeler'}</strong><small>Practice road awareness</small></span><MoveRight className="game-choice-arrow" /></button></div>
          {busy && <p className="rr-preparing">Preparing your road run…</p>}
          <div className="game-scene" aria-hidden="true"><div className="scene-signpost"><span className="scene-sign">STOP</span></div><span className="scene-caption">YOUR NEXT SAFE MOVE STARTS HERE</span></div>
        </div>}
      </section> : finished ? <section className="game-card panel game-result rr-results"><span className="game-emblem"><Trophy /></span><p className="eyebrow">RUN COMPLETE</p><h1>Good drive, learner.</h1><div className="result-score">{score}<small>safety points</small></div><div className="rr-result-grid"><div><strong>{progress}%</strong><span>route covered</span></div><div><strong>{safeDecisions}/2</strong><span>safe decisions</span></div><div><strong>{lives}/3</strong><span>lives remaining</span></div></div><section className="rr-run-review" aria-labelledby="rr-review-title">
          <div className="rr-briefing-heading"><h2 id="rr-review-title">Your driving review</h2><span className="rr-briefing-source">{localPreview ? 'PREVIEW' : review.data?.mode === 'groq' ? 'GROQ COACH' : 'RECORDED CHECKS'}</span></div>
          {localPreview ? <p>Sign in and complete a saved run to get a review of your checkpoint results.</p> : <>
            {review.isPending && <p role="status">Preparing your driving review…</p>}
            {review.isError && <div><p role="status">Your score is saved, but the review could not load.</p><button className="rr-step-back" type="button" disabled={review.isFetching} onClick={() => void review.refetch()}>Retry review</button></div>}
            {review.data && <><p>{review.data.summary}</p><div className="rr-review-checks">{review.data.checks.map(check => <article key={check.checkpoint}>
              <div><strong>{check.checkpoint === 'speed' ? 'Speed control' : 'STOP line'}</strong><span className={check.passed ? 'is-safe' : 'needs-practice'}>{check.passed ? 'Passed check' : 'Practise again'}</span></div>
              <small>Recorded speed: {check.speed_kmh.toFixed(1)} km/h</small><p>{check.advice}</p>
            </article>)}</div></>}
          </>}
          <small>Practice feedback for this game; not a driving licence assessment.</small>
        </section><button className="primary-button" type="button" onClick={restart}>Drive again</button></section> : <section className="rr-game-shell">
        <RoadRushScene vehicle={vehicle} started={routeStarted} paused={Boolean(checkpoint) || busy} resumeToken={resumeToken} onSpeed={setSpeed} onProgress={setProgress} onCheckpoint={(type, currentSpeed) => void handleCheckpoint(type, currentSpeed)} onComplete={() => void finishRun()} />
        <div className="rr-hud-top"><div className="rr-hud-brand"><span>ROAD RUSH</span><small>{vehicle.toUpperCase()} · CITY ROUTE</small></div><div className="rr-route-progress"><span>ROUTE</span><div><i style={{ width: `${progress}%` }} /></div><strong>{progress}%</strong></div><div className="rr-safety-score"><Trophy />{score}</div></div>
        {routeStarted && !checkpoint && <div className="rr-objective"><span>NEXT ROAD MOVE</span><strong>{progress < 27 ? 'Build speed smoothly' : progress < 57 ? '30 km/h zone · ease off' : 'STOP sign · brake before the line'}</strong></div>}
        {routeStarted && <div className="rr-speedometer"><strong>{speed}</strong><span>km/h</span><small>LIMIT 30</small></div>}
        {!routeStarted && <div className="rr-start-overlay"><div className="rr-start-card"><span className="game-kicker"><i /> CONTROLS CHECK</span><h2>Ready for the road?</h2><p>Steer through the city, keep below the posted limit, and bring the car to a full stop before the junction line.</p><div className="rr-control-key"><span><b>A</b><b>D</b> steer</span><span><b>W</b> accelerate</span><span><b>SPACE</b> brake</span></div><button className="primary-button" type="button" onClick={() => setRouteStarted(true)}>Start driving <MoveRight /></button></div></div>}
        {checkpoint && <div className="rr-feedback-shade"><section className={`rr-feedback-card ${checkpoint.safe ? 'is-safe' : 'needs-practice'}`}><span className="rr-feedback-icon">{checkpoint.safe ? '✓' : '!'}</span><p className="game-kicker">{checkpoint.type === 'speed' ? 'SPEED CHECK' : 'JUNCTION CHECK'}</p><h2>{checkpoint.safe ? (checkpoint.type === 'speed' ? 'Smooth and within the limit.' : 'Safe stop.') : (checkpoint.type === 'speed' ? 'Ease off before the limit.' : 'Stop fully before the line.')}</h2><p>{checkpoint.type === 'speed' ? `You crossed at ${Math.round(checkpoint.speed)} km/h. ${checkpoint.explanation}` : `Your speed was ${Math.round(checkpoint.speed)} km/h at the stop line. ${checkpoint.explanation}`}</p><button className="primary-button" type="button" disabled={busy} onClick={() => { setCheckpoint(null); setResumeToken(value => value + 1); }}>{busy ? 'Saving checkpoint…' : 'Continue driving'} <MoveRight /></button></section></div>}
        {gameError && <p className="rr-scene-error" role="alert">{gameError}</p>}
        {!checkpoint && routeStarted && <p className="rr-keyboard-hint">A / D steer <span>·</span> W accelerate <span>·</span> SPACE brake</p>}
      </section>}
    </div>}
  </div></MobileLayout>;
}
