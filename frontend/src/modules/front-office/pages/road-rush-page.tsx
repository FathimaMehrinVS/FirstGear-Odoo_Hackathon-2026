import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Bike, CarFront, Gamepad2, Trophy } from 'lucide-react';
import { MobileLayout } from '@/shared/layouts/mobile-layout';
import type { NavItem } from '@/shared/types/common';

type RoadQuestion = { sign: string; prompt: string; answers: string[]; correct: string; explanation: string };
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
  const question = questions[questionIndex];
  const didAnswerCorrectly = selectedAnswer === question?.correct;

  function chooseAnswer(answer: string) {
    if (selectedAnswer || !question || finished) return;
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

  function nextQuestion() {
    if (questionIndex >= questions.length - 1 || (selectedAnswer !== question?.correct && lives <= 0)) { setFinished(true); return; }
    setQuestionIndex((value) => value + 1);
    setSelectedAnswer(null);
  }

  function restart() { setVehicle(null); setQuestionIndex(0); setScore(0); setLives(3); setStreak(0); setSelectedAnswer(null); setFinished(false); }

  return <MobileLayout navItems={gameNav}><main className="game-page">
    <header className="game-header"><Link to="/overview" className="game-back"><ArrowLeft /> First Gear</Link><span className="game-title-mark"><Gamepad2 /> ROAD RUSH</span><span className="game-score"><Trophy /> {score}</span></header>
    {!vehicle ? <section className="game-card panel"><span className="game-emblem"><Gamepad2 /></span><p className="eyebrow">LEARN THE ROAD, ONE SIGN AT A TIME</p><h1>Ready for Road Rush?</h1><p>Choose what you are learning to drive. Answer five road-sign questions and build a safe-driving streak.</p><div className="game-choice-row"><button className="game-choice" type="button" onClick={() => setVehicle('Car')}><CarFront />Car learner</button><button className="game-choice" type="button" onClick={() => setVehicle('Two-wheeler')}><Bike />Two-wheeler</button></div><p className="game-disclaimer">Practice mode · This prototype uses local demo scoring.</p></section> : finished ? <section className="game-card panel game-result"><span className="game-emblem"><Trophy /></span><p className="eyebrow">SESSION COMPLETE</p><h1>Nice driving, learner!</h1><div className="result-score">{score}<small>points</small></div><p>You completed {questionIndex + (selectedAnswer ? 1 : 0)} questions in {vehicle} practice. Keep reviewing the explanations to build safe habits.</p><button className="primary-button" type="button" onClick={restart}>Play again</button></section> : <section className="game-card panel game-question-card"><div className="game-progress-row"><span>Question {questionIndex + 1} of {questions.length}</span><span className="life-count">{'♥'.repeat(lives)}<i>{'♥'.repeat(3-lives)}</i></span></div><div className="progress-track"><span style={{ width: `${((questionIndex + 1) / questions.length) * 100}%` }} /></div><div className="question-sign">{question.sign}</div><h1>{question.prompt}</h1><div className="answer-grid">{question.answers.map((answer) => { const chosen = selectedAnswer === answer; const correct = answer === question.correct; return <button className={`answer-button${selectedAnswer && correct ? ' correct' : ''}${chosen && !correct ? ' wrong' : ''}`} key={answer} type="button" disabled={Boolean(selectedAnswer)} onClick={() => chooseAnswer(answer)}>{answer}</button>; })}</div>{selectedAnswer && <div className={`answer-feedback ${didAnswerCorrectly ? 'good' : 'needs-review'}`}><strong>{didAnswerCorrectly ? 'Correct!' : 'Not quite.'}</strong><p>{question.explanation}</p><button className="primary-button" type="button" onClick={nextQuestion}>{questionIndex === questions.length - 1 || lives <= 0 ? 'See my result' : 'Next question'}</button></div>}<p className="game-disclaimer">{vehicle} practice · Prototype scoring; the game API will own final scores.</p></section>}
  </main></MobileLayout>;
}
