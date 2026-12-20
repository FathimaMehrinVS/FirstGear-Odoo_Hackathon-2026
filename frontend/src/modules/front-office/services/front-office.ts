import { apiClient } from '@/shared/api/api-client';
import type { Page } from '@/shared/types/common';
import type { Enquiry, FrontOfficeSummary, Invoice, Learner, LearnerDue, LearnerHistoryItem, PaymentMethod } from '../types';

type CourseApi = { id: number; code: string; name: string; price: string; lesson_count: number | null };
type EnquiryApi = {
  id: number; full_name: string; phone: string; email: string | null; source: string; course_id: number | null;
  status: Enquiry['status']; follow_up_on: string | null; lost_reason: string | null; learner_id: number | null; created_at: string;
};
type LearnerApi = { course?: string; lessons_total?: number; lessons_completed?: number; next_lesson?: string; balance_due?: string; id: number; full_name: string; phone: string; email: string | null; status: string };
type InvoiceApi = {
  id: number; invoice_no: string; learner_id: number; issue_date: string; taxable_amount: string;
  cgst_amount: string; sgst_amount: string; govt_fee_amount: string; total_amount: string;
  amount_paid: string; status: string;
  items: { item_type: string; line_total: string; unit_price: string; quantity: number }[];
};

const amount = (value: string | number | undefined) => Number(value ?? 0);

export async function getFrontOfficeSummary(): Promise<FrontOfficeSummary> {
  const { data } = await apiClient.get<{
    enquiries_this_month: number;
    trials_this_week: number;
    outstanding_total: string;
    learners_with_dues: number;
    collected_this_month: string;
    recent_enquiries: { id: number; full_name: string; phone: string; course: string | null; source: string; status: Enquiry['status']; created_at: string; trial_at: string | null }[];
  }>('/front-office/summary');
  return {
    enquiriesThisMonth: data.enquiries_this_month,
    trialsThisWeek: data.trials_this_week,
    outstandingTotal: amount(data.outstanding_total),
    learnersWithDues: data.learners_with_dues,
    collectedThisMonth: amount(data.collected_this_month),
    recentEnquiries: data.recent_enquiries.map((row) => ({
      id: row.id, fullName: row.full_name, phone: row.phone, course: row.course ?? 'Course to be selected',
      source: sourceFromApi[row.source] ?? 'Phone call', status: row.status, createdAt: row.created_at,
      trialAt: row.trial_at ?? undefined,
    })),
  };
}

export async function getLearnerHistory(id: number): Promise<LearnerHistoryItem[]> {
  const { data } = await apiClient.get<{ items: { kind: string; title: string; detail: string | null; occurred_at: string }[] }>(`/learners/${id}/history`);
  return data.items.map((item) => ({ ...item, occurredAt: item.occurred_at }));
}

export async function listDues(): Promise<Page<LearnerDue>> {
  type ApiPage = { items: { learner_id: number; full_name: string; phone: string; due: string; oldest_invoice_date: string }[]; total: number };
  const { data: first } = await apiClient.get<ApiPage>('/dues', { params: { limit: 50, offset: 0 } });
  const pages = await Promise.all(Array.from({ length: Math.ceil(first.total / 50) - 1 }, (_, index) => apiClient.get<ApiPage>('/dues', { params: { limit: 50, offset: (index + 1) * 50 } })));
  const rows = [...first.items, ...pages.flatMap((page) => page.data.items)];
  return { total: first.total, items: rows.map((row) => ({ learnerId: row.learner_id, fullName: row.full_name, phone: row.phone, due: amount(row.due), oldestInvoiceDate: row.oldest_invoice_date })) };
}

export async function createParentLink(id: number): Promise<{ path: string; expires_at: string }> {
  const { data } = await apiClient.post<{ path: string; expires_at: string }>(`/learners/${id}/parent-link`);
  return data;
}

function mapApiLearner(row: LearnerApi): Learner {
  return {
    id: row.id, fullName: row.full_name, phone: row.phone, email: row.email ?? '',
    course: row.course ?? 'No current course', lessonsCompleted: row.lessons_completed,
    lessonsTotal: row.lessons_total, nextLesson: row.next_lesson ?? undefined,
    balanceDue: row.balance_due == null ? undefined : amount(row.balance_due), status: row.status === 'completed' ? 'completed' : row.status === 'prospect' ? 'prospect' : 'active',
  };
}

async function mapApiInvoice(row: InvoiceApi, learnerName?: string): Promise<Invoice> {
  let name = learnerName;
  if (!name) {
    try { name = (await getLearner(row.learner_id)).fullName; } catch { name = `Learner #${row.learner_id}`; }
  }
  return {
    id: row.id, number: row.invoice_no, learnerId: row.learner_id, learnerName: name,
    issuedAt: row.issue_date,
    courseFee: row.items.filter((item) => item.item_type === 'course_fee').reduce((sum, item) => sum + amount(item.unit_price) * item.quantity, 0),
    cgst: amount(row.cgst_amount), sgst: amount(row.sgst_amount), governmentFee: amount(row.govt_fee_amount),
    total: amount(row.total_amount), paid: amount(row.amount_paid),
    status: row.status as Invoice['status'],
  };
}

const sourceToApi: Record<Enquiry['source'], string> = {
  WhatsApp: 'whatsapp', 'Walk-in': 'walk_in', 'Phone call': 'call',
};
const sourceFromApi: Record<string, Enquiry['source']> = { whatsapp: 'WhatsApp', walk_in: 'Walk-in', call: 'Phone call' };

export async function listApiCourses(): Promise<CourseApi[]> {
  return (await apiClient.get<CourseApi[]>('/courses')).data;
}

async function mapApiEnquiry(row: EnquiryApi, courses?: CourseApi[]): Promise<Enquiry> {
  const available = courses ?? await listApiCourses();
  return {
    id: row.id,
    fullName: row.full_name,
    phone: row.phone,
    email: row.email ?? '',
    course: available.find((course) => course.id === row.course_id)?.name ?? 'Course to be selected',
    source: sourceFromApi[row.source] ?? 'Phone call',
    status: row.status,
    createdAt: row.created_at,
    followUpAt: row.follow_up_on ?? undefined,
    lostReason: row.lost_reason ?? undefined,
    convertedLearnerId: row.learner_id ?? undefined,
  };
}


export async function listEnquiries(search = ''): Promise<Page<Enquiry>> {
  const [{ data }, courses] = await Promise.all([
    apiClient.get<{ items: EnquiryApi[]; total: number }>('/enquiries', { params: { search } }),
    listApiCourses(),
  ]);
  const items = await Promise.all(data.items.map(async (row) => {
    const enquiry = await mapApiEnquiry(row, courses);
    if (row.learner_id && ['trial_scheduled', 'trial_done'].includes(row.status)) {
      const lessons = await apiClient.get<{ lesson_type: string; status: string; starts_at: string }[]>(
        '/lessons', { params: { learner_id: row.learner_id } },
      );
      const expectedStatus = row.status === 'trial_scheduled' ? 'scheduled' : 'completed';
      const trial = lessons.data.find((lesson) => lesson.lesson_type === 'trial' && lesson.status === expectedStatus)
        ?? lessons.data.find((lesson) => lesson.lesson_type === 'trial');
      if (trial) { enquiry.trialAt = trial.starts_at; enquiry.trialStatus = trial.status; }
    }
    return enquiry;
  }));
  return { items, total: data.total };
}

export async function createEnquiry(input: Omit<Enquiry, 'id' | 'createdAt'>): Promise<Enquiry> {
  const courses = await listApiCourses();
  const course = courses.find((item) => item.name === input.course);
  const { data } = await apiClient.post<EnquiryApi>('/enquiries', {
    full_name: input.fullName,
    phone: input.phone,
    email: input.email.trim() || null,
    source: sourceToApi[input.source],
    course_id: course?.id ?? null,
    wants_trial: false,
    follow_up_on: input.followUpAt?.slice(0, 10) ?? null,
  });
  return mapApiEnquiry(data, courses);
}

export async function updateEnquiryContact(id: number, identity: Pick<Enquiry, 'fullName' | 'phone' | 'email' | 'followUpAt'>): Promise<Enquiry> {
  const { data } = await apiClient.patch<EnquiryApi>(`/enquiries/${id}`, {
    full_name: identity.fullName, phone: identity.phone, email: identity.email.trim() || null,
    follow_up_on: identity.followUpAt?.slice(0, 10) || null,
  });
  return mapApiEnquiry(data);
}

export async function updateEnquiryStatus(id: number, status: Enquiry['status'], lostReason?: string): Promise<Enquiry> {
  const { data } = await apiClient.patch<EnquiryApi>(`/enquiries/${id}`, {
    status, ...(lostReason ? { lost_reason: lostReason.trim() } : {}),
  });
  return mapApiEnquiry(data);
}

export async function listLearners(search = '', offset = 0, limit = 50): Promise<Page<Learner>> {
  const { data } = await apiClient.get<{ items: LearnerApi[]; total: number }>('/learners', { params: { search, offset, limit } });
  return { items: data.items.map(mapApiLearner), total: data.total };
}

export async function getLearner(id: number): Promise<Learner> {
  return mapApiLearner((await apiClient.get<LearnerApi>(`/learners/${id}`)).data);
}

export async function listInvoices(): Promise<Page<Invoice>> {
  type InvoicePageApi = { items: InvoiceApi[]; total: number };
  const { data: first } = await apiClient.get<InvoicePageApi>('/invoices', { params: { limit: 50, offset: 0 } });
  const pages = await Promise.all(Array.from({ length: Math.ceil(first.total / 50) - 1 }, (_, index) => apiClient.get<InvoicePageApi>('/invoices', { params: { limit: 50, offset: (index + 1) * 50 } })));
  const page = { items: [...first.items, ...pages.flatMap((result) => result.data.items)], total: first.total };
  const learnersById = new Map((await listLearners()).items.map((learner) => [learner.id, learner.fullName]));
  return { items: await Promise.all(page.items.map((row) => mapApiInvoice(row, learnersById.get(row.learner_id)))), total: page.total };
}

export async function getInvoice(id: number): Promise<Invoice> {
  return mapApiInvoice((await apiClient.get<InvoiceApi>(`/invoices/${id}`)).data);
}

export async function recordPayment(id: number, amount: number, method: PaymentMethod, reference?: string): Promise<Invoice> {
  const methods: Record<PaymentMethod, string> = { UPI: 'upi', Cash: 'cash', Card: 'card' };
  await apiClient.post(`/invoices/${id}/payments`, { amount, method: methods[method], reference_no: reference }, { headers: { 'Idempotency-Key': crypto.randomUUID() } });
  return getInvoice(id);
}


export async function getParentView(token: string): Promise<import('../types').ParentSummary> {
  const { data } = await apiClient.get<{
    learner: { full_name: string; course: string | null; next_lesson: string | null };
    balance: { total: number; completed: number; consumed: number; booked: number; remaining: number };
    licence?: { stage?: string };
    progress: { skill: string; rating: number; lesson_date: string | null; remarks: string | null }[];
  }>(`/parent/${token}`);
  const learner: Learner = {
    id: 0, fullName: data.learner.full_name, phone: '', email: '', course: data.learner.course ?? 'Course details unavailable', status: 'active',
    lessonsCompleted: data.balance.completed, lessonsTotal: data.balance.total,
    nextLesson: data.learner.next_lesson ?? undefined,
  };
  return {
    learner,
    licenceStage: data.licence?.stage,
    recentProgress: data.progress.map((item) => ({ title: item.skill, note: [item.remarks, `Instructor rating: ${item.rating}/5`].filter(Boolean).join(' · '), date: item.lesson_date ?? '' })),
  };
}

export async function bookTrial(id: number, trialAt: string, pickupAddress: string, dateOfBirth?: string): Promise<Enquiry> {
  await apiClient.post(`/enquiries/${id}/trial`,
    { starts_at: trialAt, pickup_address: pickupAddress, date_of_birth: dateOfBirth || null },
    { headers: { 'Idempotency-Key': crypto.randomUUID() } });
  const page = await listEnquiries();
  const scheduled = page.items.find((item) => item.id === id);
  if (!scheduled) throw new Error('Trial was booked, but the enquiry could not be reloaded.');
  return { ...scheduled, status: 'trial_scheduled', trialAt, pickupAddress };
}

export type ConversionInput = { full_name: string; phone: string; email: string; course_id: number };
export type ConversionResult = {
  learner: Learner;
  enrollmentId: number;
  invoice: Invoice;
  activationState: string;
  balance: { total: number; consumed: number; booked: number; remaining: number };
};

export async function convertEnquiry(id: number, input: ConversionInput): Promise<ConversionResult> {
  const { data } = await apiClient.post<{
    learner_id: number; enrollment_id: number; invoice_id: number; activation_state: string;
    balance: { total: number; consumed: number; booked: number; remaining: number };
  }>(`/enquiries/${id}/convert`, {
    full_name: input.full_name.trim(), phone: input.phone.trim(), email: input.email.trim(), course_id: input.course_id,
  });
  const learner = (await apiClient.get<LearnerApi>(`/learners/${data.learner_id}`)).data;
  const [enrollmentResponse, invoiceResponse, courses] = await Promise.all([
    apiClient.get<{ course_id: number }>('/enrollments/' + data.enrollment_id),
    apiClient.get<InvoiceApi>(`/invoices/${data.invoice_id}`),
    listApiCourses(),
  ]);
  const course = courses.find((item) => item.id === enrollmentResponse.data.course_id);
  const invoice = await mapApiInvoice(invoiceResponse.data, learner.full_name);
  return {
    learner: {
      ...mapApiLearner(learner), course: course?.name ?? 'Course enrolled',
      lessonsCompleted: data.balance.consumed, lessonsTotal: data.balance.total,
      balanceDue: invoice.total - invoice.paid,
    },
    enrollmentId: data.enrollment_id, invoice, activationState: data.activation_state, balance: data.balance,
  };
}

export async function issueLearnerInvitation(learnerId: number, email: string): Promise<{ token: string; userId: number }> {
  const { data } = await apiClient.post<{ token: string; user_id: number }>('/admin/invitations', {
    role: 'learner', learner_id: learnerId, email: email.trim(),
  }, { headers: { 'Idempotency-Key': crypto.randomUUID() } });
  return { token: data.token, userId: data.user_id };
}
