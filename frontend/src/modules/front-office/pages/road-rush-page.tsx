import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ArrowLeft, Bike, CarFront, Gamepad2, Trophy, Zap, ShieldCheck, MoveRight } from 'lucide-react';
import { MobileLayout } from '@/shared/layouts/mobile-layout';
import type { NavItem } from '@/shared/types/common';
import { apiClient } from '@/shared/api/api-client';
import { RoadRushScene, type RoadRushCheckpoint } from './road-rush-scene';
import './road-rush.css';

type RoadQuestion = { id?: number; sign: string; prompt: string; answers: string[]; correct?: string; explanation?: string };
const questions: RoadQuestion[] = [
  { sign: 'STOP', prompt: 'What should you do at a red octagonal sign?', answers: ['Slow down and continue', 'Stop fully, then proceed when safe', 'Sound the horn and turn'], correct: 'Stop fully, then proceed when safe', explanation: 'A STOP sign requires a complete stop before the line or crossing.' },
  { sign: '30', prompt: 'A circular sign with a red border and “30” means:', answers: ['Minimum speed 30 km/h', 'Speed limit 30 km/h', 'Road number 30'], correct: 'Speed limit 30 km/h', explanation: 'A red-bordered speed sign shows the maximum permitted speed.' },
  { sign: '↗', prompt: 'A warning sign for a right bend tells you to:', answers: ['Turn right at the next road', 'Expect a right-hand curve ahead', 'Overtake on the right'], correct: 'Expect a right-hand curve ahead', explanation: 'Slow down and stay in your lane as the road bends to the right.' },
  { sign: 'P', prompt: 'A crossed-out parking sign means:', answers: ['Parking is allowed briefly', 'No parking in the marked area', 'Only two-wheelers may park'], correct: 'No parking in the marked area', explanation: 'The crossed-out P indicates parking is prohibited where the sign applies.' },
  { sign: '🚸', prompt: 'When you see a school crossing warning, you should:', answers: ['Increase speed to clear the area', 'Slow down and watch for pedestrians', 'Stop only if someone waves'], correct: 'Slow down and watch for pedestrians', explanation: 'Children may cross unexpectedly; approach carefully and be ready to stop.' },
];
const gameNav: NavItem[] = [
  { label: 'Road Rush', path: '/m/road-rush', icon: Gamepad2 },
];

const briefingFallback = 'Keep to 30 km/h at the speed checkpoint, stop fully before the STOP line, use the driving controls, and read the feedback at each checkpoint.';
type GameBriefing = { mode: 'groq' | 'rules'; coach_message: string };

export function RoadRushPage() {
  const localPreview = import.meta.env.DEV && new URLSearchParams(window.location.search).get('preview') === '1';
  const briefing = useQuery({
    queryKey: ['road-rush-briefing'],
    enabled: !localPreview,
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
  const [deck, setDeck] = useState<RoadQuestion[]>([]);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [gameError, setGameError] = useState('');
  const [busy, setBusy] = useState(false);
  const speedQuestion = deck.find(item => /30|speed limit/i.test(item.sign + ' ' + item.prompt));
  const stopQuestion = deck.find(item => /stop/i.test(item.sign + ' ' + item.prompt));

  async function startGame(choice: 'Car' | 'Two-wheeler') {
    if (busy) return;
    setBusy(true); setGameError(''); setScore(0); setLives(3); setSpeed(0); setProgress(0);
    setRouteStarted(false); setCheckpoint(null); setFinished(false); setSessionId(null); setDeck([]); setSafeDecisions(0); setResumeToken(0);
    if (localPreview) {
      setDeck(questions); setVehicle(choice); setBusy(false); return;
    }
    try {
      const { data } = await apiClient.post<{ id: number; questions: { id: number; question: string; options: string[]; sign_code: string | null; category: string | null }[] }>('/game/sessions', {
        vehicle_type: choice === 'Car' ? 'car' : 'two_wheeler', level: 'city',
      });
      if (!data.questions.length) throw new Error('No practice questions are available.');
      setSessionId(data.id);
      setDeck(data.questions.map((item) => ({ id: item.id, sign: item.sign_code ?? item.category ?? 'ROAD', prompt: item.question, answers: item.options })));
      setVehicle(choice);
    } catch {
      setVehicle(null);
      setGameError('Road Rush could not start. Sign in as a learner and try again.');
    } finally { setBusy(false); }
  }

  async function handleCheckpoint(type: RoadRushCheckpoint, currentSpeed: number) {
    const safe = type === 'speed' ? currentSpeed <= 30 : currentSpeed <= 1.5;
    const target = type === 'speed' ? speedQuestion : stopQuestion;
    const correctIndex = target?.answers.findIndex(answer => type === 'speed'
      ? /speed limit|maximum.*speed|not exceed/i.test(answer)
      : /stop fully|full stop|complete stop|stop before/i.test(answer)) ?? -1;
    const incorrectIndex = target?.answers.findIndex((_, index) => index !== correctIndex) ?? -1;
    let explanation = target?.explanation ?? (type === 'speed'
      ? 'Keep your speed at or below the posted limit.'
      : 'A STOP sign requires a complete stop before the line.');
    if (safe) setSafeDecisions(value => value + 1);
    setBusy(sessionId !== null && !!target?.id && (safe ? correctIndex : incorrectIndex) >= 0);
    setGameError('');
    if (sessionId !== null && target?.id && (safe ? correctIndex : incorrectIndex) >= 0) {
      try {
        const { data } = await apiClient.post<{ score: number; lives: number; explanation: string }>(`/game/sessions/${sessionId}/answers`, {
          question_id: target.id,
          chosen_index: safe ? correctIndex : incorrectIndex,
        });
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
        setGameError('The final session score could not be saved.');
      }
    }
    setFinished(true);
    setRouteStarted(false);
    setBusy(false);
  }

  function restart() {
    setBusy(false); setVehicle(null); setLobbyStep('rules'); setScore(0); setLives(3); setSafeDecisions(0); setSpeed(0); setProgress(0); setResumeToken(0);
    setRouteStarted(false); setCheckpoint(null); setFinished(false); setSessionId(null); setDeck([]); setGameError('');
  }

  return <MobileLayout navItems={gameNav}><main className="game-page road-rush-page">
    <header className="game-header"><Link to={localPreview ? '/m/home?preview=1' : '/m/home'} className="game-back"><ArrowLeft /> First Gear</Link><span className="game-title-mark"><Gamepad2 /> ROAD RUSH</span><span className="game-score"><Trophy /> {score}</span></header>
    <div className="road-rush-content">
      {gameError && <p className="game-disclaimer road-rush-error" role="alert">{gameError}</p>}
      {!vehicle ? <section className="game-card panel game-lobby">
        <div className="rr-stepper" aria-label="Road Rush setup">
          <div className={lobbyStep === 'rules' ? 'is-active' : 'is-done'}><i>{lobbyStep === 'vehicle' ? '✓' : '01'}</i><span>Read the rules</span></div>
          <b />
          <div className={lobbyStep === 'vehicle' ? 'is-active' : ''}><i>02</i><span>Choose a vehicle</span></div>
        </div>
        {lobbyStep === 'rules' ? <div className="rr-lobby-step rr-rules-step">
          <span className="game-kicker"><i /> BEFORE YOU DRIVE</span>
          <h1>Know the road.<br /><em>Then take the wheel.</em></h1>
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
          <h1>Choose your <em>vehicle.</em></h1>
          <p className="rr-step-description">Pick the vehicle you want to practice with. Your city route is ready.</p>
          <div className="game-choice-row"><button className="game-choice" type="button" disabled={busy} onClick={() => void startGame('Car')}><span className="game-choice-icon"><CarFront /></span><span><strong>{busy ? 'Preparing…' : 'Car learner'}</strong><small>Take the driver’s seat</small></span><MoveRight className="game-choice-arrow" /></button><button className="game-choice" type="button" disabled={busy} onClick={() => void startGame('Two-wheeler')}><span className="game-choice-icon"><Bike /></span><span><strong>{busy ? 'Preparing…' : 'Two-wheeler'}</strong><small>Practice road awareness</small></span><MoveRight className="game-choice-arrow" /></button></div>
          {busy && <p className="rr-preparing">Preparing your road run…</p>}
          <div className="game-scene" aria-hidden="true"><div className="scene-signpost"><span className="scene-sign">STOP</span></div><span className="scene-caption">YOUR NEXT SAFE MOVE STARTS HERE</span></div>
        </div>}
      </section> : finished ? <section className="game-card panel game-result rr-results"><span className="game-emblem"><Trophy /></span><p className="eyebrow">RUN COMPLETE</p><h1>Good drive, learner.</h1><div className="result-score">{score}<small>safety points</small></div><div className="rr-result-grid"><div><strong>{progress}%</strong><span>route covered</span></div><div><strong>{safeDecisions}/2</strong><span>safe decisions</span></div><div><strong>{lives}/3</strong><span>lives remaining</span></div></div><p>Review the feedback from each sign, then take another run to build safer habits.</p><button className="primary-button" type="button" onClick={restart}>Drive again</button></section> : <section className="rr-game-shell">
        <RoadRushScene vehicle={vehicle} started={routeStarted} paused={Boolean(checkpoint) || busy} resumeToken={resumeToken} onSpeed={setSpeed} onProgress={setProgress} onCheckpoint={(type, currentSpeed) => void handleCheckpoint(type, currentSpeed)} onComplete={() => void finishRun()} />
        <div className="rr-hud-top"><div className="rr-hud-brand"><span>ROAD RUSH</span><small>{vehicle.toUpperCase()} · CITY ROUTE</small></div><div className="rr-route-progress"><span>ROUTE</span><div><i style={{ width: `${progress}%` }} /></div><strong>{progress}%</strong></div><div className="rr-safety-score"><Trophy />{score}</div></div>
        {routeStarted && !checkpoint && <div className="rr-objective"><span>NEXT ROAD MOVE</span><strong>{progress < 27 ? 'Build speed smoothly' : progress < 57 ? '30 km/h zone · ease off' : 'STOP sign · brake before the line'}</strong></div>}
        {routeStarted && <div className="rr-speedometer"><strong>{speed}</strong><span>km/h</span><small>LIMIT 30</small></div>}
        {!routeStarted && <div className="rr-start-overlay"><div className="rr-start-card"><span className="game-kicker"><i /> CONTROLS CHECK</span><h2>Ready for the road?</h2><p>Steer through the city, keep below the posted limit, and bring the car to a full stop before the junction line.</p><div className="rr-control-key"><span><b>A</b><b>D</b> steer</span><span><b>W</b> accelerate</span><span><b>SPACE</b> brake</span></div><button className="primary-button" type="button" onClick={() => setRouteStarted(true)}>Start driving <MoveRight /></button></div></div>}
        {checkpoint && <div className="rr-feedback-shade"><section className={`rr-feedback-card ${checkpoint.safe ? 'is-safe' : 'needs-practice'}`}><span className="rr-feedback-icon">{checkpoint.safe ? '✓' : '!'}</span><p className="game-kicker">{checkpoint.type === 'speed' ? 'SPEED CHECK' : 'JUNCTION CHECK'}</p><h2>{checkpoint.safe ? (checkpoint.type === 'speed' ? 'Smooth and within the limit.' : 'Safe stop.') : (checkpoint.type === 'speed' ? 'Ease off before the limit.' : 'Stop fully before the line.')}</h2><p>{checkpoint.type === 'speed' ? `You crossed at ${Math.round(checkpoint.speed)} km/h. ${checkpoint.explanation}` : `Your speed was ${Math.round(checkpoint.speed)} km/h at the stop line. ${checkpoint.explanation}`}</p><button className="primary-button" type="button" disabled={busy} onClick={() => { setCheckpoint(null); setResumeToken(value => value + 1); }}>{busy ? 'Saving checkpoint…' : 'Continue driving'} <MoveRight /></button></section></div>}
        {gameError && <p className="rr-scene-error" role="alert">{gameError}</p>}
        {!checkpoint && routeStarted && <p className="rr-keyboard-hint">A / D steer <span>·</span> W accelerate <span>·</span> SPACE brake</p>}
      </section>}
    </div>
  </main></MobileLayout>;
}
