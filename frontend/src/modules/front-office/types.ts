export type EnquiryStatus = 'new' | 'contacted' | 'trial_scheduled' | 'trial_done' | 'converted' | 'lost';
export type EnquirySource = 'WhatsApp' | 'Walk-in' | 'Phone call';

export type Enquiry = {
  id: number;
  fullName: string;
  phone: string;
  email: string;
  course: string;
  source: EnquirySource;
  status: EnquiryStatus;
  createdAt: string;
  followUpAt?: string;
  lostReason?: string;
  trialAt?: string;
  trialStatus?: string;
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
  lessonsCompleted?: number;
  lessonsTotal?: number;
  balanceDue?: number;
  nextLesson?: string;
};

export type Invoice = {
  id: number;
  number: string;
  learnerId: number;
  learnerName: string;
  issuedAt: string;
  dueAt?: string;
  courseFee: number;
  cgst: number;
  sgst: number;
  governmentFee: number;
  total: number;
  paid: number;
  status: 'unpaid' | 'partially_paid' | 'paid' | 'overdue' | 'void';
};

export type PaymentMethod = 'UPI' | 'Cash' | 'Card';

export type ParentSummary = {
  learner: Learner;
  licenceStage?: string;
  recentProgress: { title: string; note: string; date: string }[];
};

export type LearnerHistoryItem = {
  kind: string;
  title: string;
  detail?: string | null;
  occurredAt: string;
};

export type LearnerDue = {
  learnerId: number;
  fullName: string;
  phone: string;
  due: number;
  oldestInvoiceDate: string;
};

export type FrontOfficeSummary = {
  enquiriesThisMonth: number;
  trialsThisWeek: number;
  outstandingTotal: number;
  learnersWithDues: number;
  collectedThisMonth: number;
  recentEnquiries: (Pick<Enquiry, 'id' | 'fullName' | 'phone' | 'status' | 'createdAt'> & {
    course: string;
    source: Enquiry['source'];
    trialAt?: string;
  })[];
};
