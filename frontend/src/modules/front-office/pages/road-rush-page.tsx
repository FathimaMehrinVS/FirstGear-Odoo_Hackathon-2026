import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Bike, CarFront, Gamepad2, Trophy } from 'lucide-react';
import { MobileLayout } from '@/shared/layouts/mobile-layout';
import type { NavItem } from '@/shared/types/common';
import { apiClient, withMocks } from '@/shared/api/api-client';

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

export function RoadRushPage() {
  const [vehicle, setVehicle] = useState<'Car' | 'Two-wheeler' | null>(null);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [score, setScore] = useState(0);
  const [lives, setLives] = useState(3);
  const [streak, setStreak] = useState(0);
  const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null);
  const [finished, setFinished] = useState(false);
  const [deck, setDeck] = useState<RoadQuestion[]>(questions);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [serverAnswer, setServerAnswer] = useState<{ is_correct: boolean; correct_index: number; explanation: string } | null>(null);
  const [gameError, setGameError] = useState('');
  const [busy, setBusy] = useState(false);
  const question = deck[questionIndex];
  const didAnswerCorrectly = serverAnswer ? serverAnswer.is_correct : selectedAnswer === question?.correct;

  async function startGame(choice: 'Car' | 'Two-wheeler') {
    if (busy) return;
    setBusy(true); setGameError(''); setQuestionIndex(0); setScore(0); setLives(3); setStreak(0);
    setSelectedAnswer(null); setServerAnswer(null); setFinished(false); setSessionId(null); setDeck(questions);
    if (withMocks()) { setVehicle(choice); setBusy(false); return; }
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

  async function chooseAnswer(answer: string, answerIndex: number) {
    if (selectedAnswer || !question || finished || busy) return;
    setGameError('');
    if (sessionId !== null && question.id !== undefined) {
      setBusy(true);
      try {
        const { data } = await apiClient.post<{ is_correct: boolean; correct_index: number; explanation: string; score: number; streak: number; lives: number }>(`/game/sessions/${sessionId}/answers`, {
          question_id: question.id, chosen_index: answerIndex,
        });
        setServerAnswer(data);
        setSelectedAnswer(answer);
        setScore(data.score);
        setStreak(data.streak);
        setLives(data.lives);
      } catch {
        setGameError('Your answer could not be saved. Please choose again.');
      } finally { setBusy(false); }
      return;
    }
    setSelectedAnswer(answer);
    if (answer === question.correct) {
      const nextStreak = streak + 1;
      setStreak(nextStreak);
      setScore((value) => value + 10 + (nextStreak % 3 === 0 ? 5 : 0));
    } else {
      setStreak(0);
      setLives((value) => Math.max(0, value - 1));
      setScore((value) => Math.max(0, value - 5));
    }
  }

  async function nextQuestion() {
    if (busy) return;
    if (questionIndex >= deck.length - 1 || lives <= 0) {
      if (sessionId !== null) {
        setBusy(true); setGameError('');
        try {
          const { data } = await apiClient.post<{ score: number }>(`/game/sessions/${sessionId}/finish`);
          setScore(data.score);
        } catch {
          setGameError('The session result could not be saved. Please retry.');
          return;
        } finally { setBusy(false); }
      }
      setFinished(true);
      return;
    }
    setQuestionIndex((value) => value + 1);
    setSelectedAnswer(null);
    setServerAnswer(null);
  }

  function restart() { setBusy(false); setVehicle(null); setQuestionIndex(0); setScore(0); setLives(3); setStreak(0); setSelectedAnswer(null); setServerAnswer(null); setFinished(false); setSessionId(null); setDeck(questions); setGameError(''); }

  return <MobileLayout navItems={gameNav}><main className="game-page">
    <header className="game-header"><Link to="/overview" className="game-back"><ArrowLeft /> First Gear</Link><span className="game-title-mark"><Gamepad2 /> ROAD RUSH</span><span className="game-score"><Trophy /> {score}</span></header>
    {gameError && <p className="game-disclaimer" role="alert">{gameError}</p>}
    {!vehicle ? <section className="game-card panel"><span className="game-emblem"><Gamepad2 /></span><p className="eyebrow">LEARN THE ROAD, ONE SIGN AT A TIME</p><h1>Ready for Road Rush?</h1><p>Choose what you are learning to drive. Answer road-sign questions and build a safe-driving streak.</p><div className="game-choice-row"><button className="game-choice" type="button" disabled={busy} onClick={() => void startGame('Car')}><CarFront />{busy ? 'Starting…' : 'Car learner'}</button><button className="game-choice" type="button" disabled={busy} onClick={() => void startGame('Two-wheeler')}><Bike />{busy ? 'Starting…' : 'Two-wheeler'}</button></div><p className="game-disclaimer">Practice mode · Scores are saved to your learner account when signed in.</p></section> : finished ? <section className="game-card panel game-result"><span className="game-emblem"><Trophy /></span><p className="eyebrow">SESSION COMPLETE</p><h1>Nice driving, learner!</h1><div className="result-score">{score}<small>points</small></div><p>You completed {questionIndex + (selectedAnswer ? 1 : 0)} questions in {vehicle} practice. Keep reviewing the explanations to build safe habits.</p><button className="primary-button" type="button" onClick={restart}>Play again</button></section> : question && <section className="game-card panel game-question-card"><div className="game-progress-row"><span>Question {questionIndex + 1} of {deck.length}</span><span className="life-count">{'♥'.repeat(lives)}<i>{'♥'.repeat(3-lives)}</i></span></div><div className="progress-track"><span style={{ width: `${((questionIndex + 1) / deck.length) * 100}%` }} /></div><div className="question-sign">{question.sign}</div><h1>{question.prompt}</h1><div className="answer-grid">{question.answers.map((answer, index) => { const chosen = selectedAnswer === answer; const correct = serverAnswer ? index === serverAnswer.correct_index : answer === question.correct; return <button className={`answer-button${selectedAnswer && correct ? ' correct' : ''}${chosen && !didAnswerCorrectly ? ' wrong' : ''}`} key={answer} type="button" disabled={Boolean(selectedAnswer) || busy} onClick={() => void chooseAnswer(answer, index)}>{answer}</button>; })}</div>{selectedAnswer && <div className={`answer-feedback ${didAnswerCorrectly ? 'good' : 'needs-review'}`}><strong>{didAnswerCorrectly ? 'Correct!' : 'Not quite.'}</strong><p>{serverAnswer?.explanation ?? question.explanation}</p><button className="primary-button" type="button" disabled={busy} onClick={() => void nextQuestion()}>{busy ? 'Saving…' : questionIndex === deck.length - 1 || lives <= 0 ? 'See my result' : 'Next question'}</button></div>}<p className="game-disclaimer">{vehicle} practice · Scoring is recorded by the game service.</p></section>}
  </main></MobileLayout>;
}
