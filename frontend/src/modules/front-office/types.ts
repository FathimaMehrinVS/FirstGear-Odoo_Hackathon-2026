export type EnquiryStatus = 'new' | 'contacted' | 'trial_scheduled' | 'trial_done' | 'converted' | 'lost';
export type EnquirySource = 'WhatsApp' | 'Walk-in' | 'Phone call' | 'Website' | 'Referral';

export type Enquiry = {
  id: number;
  fullName: string;
  phone: string;
  course: string;
  source: EnquirySource;
  status: EnquiryStatus;
  createdAt: string;
  followUpAt?: string;
  trialAt?: string;
  pickupAddress?: string;
  convertedLearnerId?: number;
};

export type Learner = {
  id: number;
  fullName: string;
  phone: string;
  email: string;
  course: string;
  status: 'active' | 'completed' | 'prospect';
  lessonsCompleted: number;
  lessonsTotal: number;
  balanceDue: number;
  nextLesson?: string;
};

export type Invoice = {
  id: number;
  number: string;
  learnerId: number;
  learnerName: string;
  issuedAt: string;
  dueAt: string;
  courseFee: number;
  cgst: number;
  sgst: number;
  governmentFee: number;
  total: number;
  paid: number;
  status: 'unpaid' | 'partially_paid' | 'paid' | 'overdue';
};

export type PaymentMethod = 'UPI' | 'Cash' | 'Card';

export type ParentSummary = {
  learner: Learner;
  invoices: Invoice[];
  recentProgress: { title: string; note: string; date: string }[];
};
