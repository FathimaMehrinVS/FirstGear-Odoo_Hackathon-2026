import { ArrowLeft, Construction } from 'lucide-react';
import { Link } from 'react-router-dom';

type FrontOfficePlaceholderProps = { title: string };

export function FrontOfficePlaceholder({ title }: FrontOfficePlaceholderProps) {
  return (
    <section className="placeholder-page">
      <span className="placeholder-icon"><Construction /></span>
      <p className="eyebrow">FRONT OFFICE · IN PROGRESS</p>
      <h1>{title}</h1>
      <p className="page-subtitle">This page is part of the Member 1 build and will be completed in a later step.</p>
      <Link className="back-link" to="/overview"><ArrowLeft /> Back to overview</Link>
    </section>
  );
}
