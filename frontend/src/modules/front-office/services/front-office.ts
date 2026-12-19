import { apiClient, withMocks } from '@/shared/api/api-client';
import type { Page } from '@/shared/types/common';
import type { Enquiry, FrontOfficeSummary, Invoice, Learner, LearnerDue, LearnerHistoryItem, PaymentMethod } from '../types';
import { demoEnquiries, demoInvoices, demoLearners } from '../mocks/front-office';

type CourseApi = { id: number; code: string; name: string; price: string; lesson_count: number | null };
type EnquiryApi = {
  id: number; full_name: string; phone: string; source: string; course_id: number | null;
  status: Enquiry['status']; follow_up_on: string | null; learner_id: number | null; created_at: string;
};
type LearnerApi = { id: number; full_name: string; phone: string; email: string | null; status: string };
type InvoiceApi = {
  id: number; invoice_no: string; learner_id: number; issue_date: string; taxable_amount: string;
  cgst_amount: string; sgst_amount: string; govt_fee_amount: string; total_amount: string;
  amount_paid: string; status: string;
  items: { item_type: string; line_total: string; unit_price: string; quantity: number }[];
};

const amount = (value: string | number | undefined) => Number(value ?? 0);

export async function getFrontOfficeSummary(): Promise<FrontOfficeSummary> {
  if (!withMocks()) {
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
  const openInvoices = invoices.filter((invoice) => invoice.status !== 'void' && invoice.total > invoice.paid);
  const recent = [...enquiries].sort((a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt)).slice(0, 5);
  return {
    enquiriesThisMonth: enquiries.length,
    trialsThisWeek: enquiries.filter((item) => item.status === 'trial_scheduled').length,
    outstandingTotal: openInvoices.reduce((sum, invoice) => sum + invoice.total - invoice.paid, 0),
    learnersWithDues: new Set(openInvoices.filter((invoice) => invoice.total > invoice.paid).map((invoice) => invoice.learnerId)).size,
    collectedThisMonth: invoices.reduce((sum, invoice) => sum + invoice.paid, 0),
    recentEnquiries: recent,
  };
}

export async function getLearnerHistory(id: number): Promise<LearnerHistoryItem[]> {
  if (!withMocks()) {
    const { data } = await apiClient.get<{ items: { kind: string; title: string; detail: string | null; occurred_at: string }[] }>(`/learners/${id}/history`);
    return data.items.map((item) => ({ ...item, occurredAt: item.occurred_at }));
  }
  return [];
}

export async function listDues(): Promise<Page<LearnerDue>> {
  if (!withMocks()) {
    type ApiPage = { items: { learner_id: number; full_name: string; phone: string; due: string; oldest_invoice_date: string }[]; total: number };
    const { data: first } = await apiClient.get<ApiPage>('/dues', { params: { limit: 50, offset: 0 } });
    const pages = await Promise.all(Array.from({ length: Math.ceil(first.total / 50) - 1 }, (_, index) => apiClient.get<ApiPage>('/dues', { params: { limit: 50, offset: (index + 1) * 50 } })));
    const rows = [...first.items, ...pages.flatMap((page) => page.data.items)];
    return { total: first.total, items: rows.map((row) => ({ learnerId: row.learner_id, fullName: row.full_name, phone: row.phone, due: amount(row.due), oldestInvoiceDate: row.oldest_invoice_date })) };
  }
  const dueByLearner = new Map<number, LearnerDue>();
  for (const invoice of invoices) {
    if (invoice.status === 'void' || invoice.total <= invoice.paid) continue;
    const learner = learners.find((item) => item.id === invoice.learnerId);
    if (!learner) continue;
    const row = dueByLearner.get(learner.id) ?? { learnerId: learner.id, fullName: learner.fullName, phone: learner.phone, due: 0, oldestInvoiceDate: invoice.issuedAt };
    row.due += invoice.total - invoice.paid;
    if (Date.parse(invoice.issuedAt) < Date.parse(row.oldestInvoiceDate)) row.oldestInvoiceDate = invoice.issuedAt;
    dueByLearner.set(learner.id, row);
  }
  const items = [...dueByLearner.values()].sort((a, b) => Date.parse(a.oldestInvoiceDate) - Date.parse(b.oldestInvoiceDate));
  return { items, total: items.length };
}

export async function createParentLink(id: number): Promise<{ path: string }> {
  if (!withMocks()) {
    const { data } = await apiClient.post<{ path: string }>(`/learners/${id}/parent-link`);
    return data;
  }
  if (!learners.some((learner) => learner.id === id)) throw new Error('Learner was not found.');
  return { path: `/p/demo-parent-${id}` };
}

function mapApiLearner(row: LearnerApi): Learner {
  return {
    id: row.id, fullName: row.full_name, phone: row.phone, email: row.email ?? '',
    course: 'Course details unavailable', status: row.status === 'completed' ? 'completed' : row.status === 'prospect' ? 'prospect' : 'active',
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

async function listApiCourses(): Promise<CourseApi[]> {
  return (await apiClient.get<CourseApi[]>('/courses')).data;
}

async function mapApiEnquiry(row: EnquiryApi, courses?: CourseApi[]): Promise<Enquiry> {
  const available = courses ?? await listApiCourses();
  return {
    id: row.id,
    fullName: row.full_name,
    phone: row.phone,
    course: available.find((course) => course.id === row.course_id)?.name ?? 'Course to be selected',
    source: sourceFromApi[row.source] ?? 'Phone call',
    status: row.status,
    createdAt: row.created_at,
    followUpAt: row.follow_up_on ?? undefined,
    convertedLearnerId: row.learner_id ?? undefined,
  };
}

let enquiries = [...demoEnquiries];
let learners = [...demoLearners];
let invoices = [...demoInvoices];

export async function listEnquiries(search = ''): Promise<Page<Enquiry>> {
  if (!withMocks()) {
    const [{ data }, courses] = await Promise.all([
      apiClient.get<{ items: EnquiryApi[]; total: number }>('/enquiries', { params: { search } }),
      listApiCourses(),
    ]);
    return { items: await Promise.all(data.items.map((row) => mapApiEnquiry(row, courses))), total: data.total };
  }
  const term = search.trim().toLowerCase();
  const items = enquiries.filter((item) => !term || item.fullName.toLowerCase().includes(term) || item.phone.includes(term));
  return { items, total: items.length };
}

export async function createEnquiry(input: Omit<Enquiry, 'id' | 'createdAt'>): Promise<Enquiry> {
  if (!withMocks()) {
    const courses = await listApiCourses();
    const course = courses.find((item) => item.name === input.course);
    const { data } = await apiClient.post<EnquiryApi>('/enquiries', {
      full_name: input.fullName,
      phone: input.phone,
      source: sourceToApi[input.source],
      course_id: course?.id ?? null,
      wants_trial: false,
      follow_up_on: input.followUpAt?.slice(0, 10) ?? null,
    });
    return mapApiEnquiry(data, courses);
  }
  const record: Enquiry = { ...input, id: Date.now(), createdAt: new Date().toISOString() };
  enquiries = [record, ...enquiries];
  return record;
}

export async function updateEnquiryStatus(id: number, status: Enquiry['status']): Promise<Enquiry> {
  if (!withMocks()) {
    const { data } = await apiClient.patch<EnquiryApi>(`/enquiries/${id}`, { status });
    return mapApiEnquiry(data);
  }
  enquiries = enquiries.map((item) => item.id === id ? { ...item, status } : item);
  const updated = enquiries.find((item) => item.id === id);
  if (!updated) throw new Error('Enquiry not found.');
  return updated;
}

export async function listLearners(search = ''): Promise<Page<Learner>> {
  if (!withMocks()) {
    const { data } = await apiClient.get<{ items: LearnerApi[]; total: number }>('/learners', { params: { search } });
    return { items: data.items.map(mapApiLearner), total: data.total };
  }
  const term = search.trim().toLowerCase();
  const items = learners.filter((item) => !term || item.fullName.toLowerCase().includes(term) || item.phone.includes(term));
  return { items, total: items.length };
}

export async function getLearner(id: number): Promise<Learner> {
  if (!withMocks()) return mapApiLearner((await apiClient.get<LearnerApi>(`/learners/${id}`)).data);
  const learner = learners.find((item) => item.id === id);
  if (!learner) throw new Error('Learner not found.');
  return learner;
}

export async function listInvoices(): Promise<Page<Invoice>> {
  if (!withMocks()) {
    type InvoicePageApi = { items: InvoiceApi[]; total: number };
    const { data: first } = await apiClient.get<InvoicePageApi>('/invoices', { params: { limit: 50, offset: 0 } });
    const pages = await Promise.all(Array.from({ length: Math.ceil(first.total / 50) - 1 }, (_, index) => apiClient.get<InvoicePageApi>('/invoices', { params: { limit: 50, offset: (index + 1) * 50 } })));
    const page = { items: [...first.items, ...pages.flatMap((result) => result.data.items)], total: first.total };
    const learnersById = new Map((await listLearners()).items.map((learner) => [learner.id, learner.fullName]));
    return { items: await Promise.all(page.items.map((row) => mapApiInvoice(row, learnersById.get(row.learner_id)))), total: page.total };
  }
  return { items: invoices, total: invoices.length };
}

export async function getInvoice(id: number): Promise<Invoice> {
  if (!withMocks()) return mapApiInvoice((await apiClient.get<InvoiceApi>(`/invoices/${id}`)).data);
  const invoice = invoices.find((item) => item.id === id);
  if (!invoice) throw new Error('Invoice not found.');
  return invoice;
}

export async function recordPayment(id: number, amount: number, method: PaymentMethod, reference?: string): Promise<Invoice> {
  if (!withMocks()) {
    const methods: Record<PaymentMethod, string> = { UPI: 'upi', Cash: 'cash', Card: 'card' };
    await apiClient.post(`/invoices/${id}/payments`, { amount, method: methods[method], reference_no: reference }, { headers: { 'Idempotency-Key': crypto.randomUUID() } });
    return getInvoice(id);
  }
  const index = invoices.findIndex((item) => item.id === id);
  if (index < 0) throw new Error('Invoice not found.');
  const invoice = invoices[index];
  if (amount <= 0 || amount > invoice.total - invoice.paid) throw new Error('Enter an amount up to the remaining balance.');
  const paid = invoice.paid + amount;
  const status = paid >= invoice.total ? 'paid' : 'partially_paid';
  invoices[index] = { ...invoice, paid, status };
  learners = learners.map((learner) => learner.id === invoice.learnerId && learner.balanceDue !== undefined ? { ...learner, balanceDue: Math.max(0, learner.balanceDue - amount) } : learner);
  return invoices[index];
}

export function listMockLearners() { return learners; }
export function listMockInvoices() { return invoices; }

export async function getParentView(token: string): Promise<import('../types').ParentSummary> {
  if (!withMocks()) {
    const { data } = await apiClient.get<{
      learner: { full_name: string; course: string | null; next_lesson: string | null };
      balance: { total: number; consumed: number; booked: number; remaining: number };
      due: string;
      progress: { skill: string; rating: number; lesson_date: string | null; remarks: string | null }[];
      invoices: { id: number; invoice_no: string; issue_date: string; total_amount: string; amount_paid: string; status: string }[];
    }>(`/parent/${token}`);
    const learner: Learner = {
      id: 0, fullName: data.learner.full_name, phone: '', email: '', course: data.learner.course ?? 'Course details unavailable', status: 'active',
      lessonsCompleted: data.balance.consumed, lessonsTotal: data.balance.total, balanceDue: amount(data.due),
      nextLesson: data.learner.next_lesson ?? undefined,
    };
    return {
      learner,
      invoices: data.invoices.map((invoice) => ({
        id: invoice.id, number: invoice.invoice_no, learnerId: learner.id, learnerName: learner.fullName,
        issuedAt: invoice.issue_date, courseFee: 0, cgst: 0, sgst: 0, governmentFee: 0,
        total: amount(invoice.total_amount), paid: amount(invoice.amount_paid), status: invoice.status as Invoice['status'],
      })),
      recentProgress: data.progress.map((item) => ({ title: item.skill, note: [item.remarks, `Instructor rating: ${item.rating}/5`].filter(Boolean).join(' · '), date: item.lesson_date ?? '' })),
    };
  }
  const id = token === 'demo-parent' ? learners[0]?.id : Number(token.replace('demo-parent-', ''));
  const learner = learners.find((item) => item.id === id);
  if (!learner) throw new Error('This parent link is invalid or has expired.');
  return {
    learner,
    invoices: invoices.filter((invoice) => invoice.learnerId === learner.id),
    recentProgress: [
      { title: 'Hill start practice', note: 'Good clutch control. Keep working on a steady start on an incline.', date: '2026-12-18T09:30:00Z' },
      { title: 'Road positioning', note: 'Maintained safe lane position through the junction.', date: '2026-12-17T08:00:00Z' },
    ],
  };
}

export async function bookTrial(id: number, trialAt: string, pickupAddress: string, dateOfBirth?: string): Promise<Enquiry> {
  if (!withMocks()) {
    await apiClient.post(`/enquiries/${id}/trial`, { starts_at: trialAt, pickup_address: pickupAddress, date_of_birth: dateOfBirth || null });
    const page = await listEnquiries();
    const scheduled = page.items.find((item) => item.id === id);
    if (!scheduled) throw new Error('Trial was booked, but the enquiry could not be reloaded.');
    return { ...scheduled, status: 'trial_scheduled', trialAt, pickupAddress };
  }
  const item = enquiries.find((enquiry) => enquiry.id === id);
  if (!item) throw new Error('Enquiry not found.');
  if (item.status === 'lost' || item.status === 'converted') throw new Error('This enquiry cannot be scheduled for a trial.');
  enquiries = enquiries.map((enquiry) => enquiry.id === id ? { ...enquiry, status: 'trial_scheduled', trialAt, followUpAt: trialAt, pickupAddress } : enquiry);
  return enquiries.find((enquiry) => enquiry.id === id)!;
}

export async function convertEnquiry(id: number): Promise<Learner> {
  if (!withMocks()) {
    const { data } = await apiClient.post<{ learner_id: number; enrollment_id: number; invoice_id: number; balance: { total: number; consumed: number } }>(`/enquiries/${id}/convert`, {});
    const learner = (await apiClient.get<Record<string, unknown>>(`/learners/${data.learner_id}`)).data;
    const [enrollmentResponse, invoiceResponse, courses] = await Promise.all([
      apiClient.get<{ course_id: number }>('/enrollments/' + data.enrollment_id),
      apiClient.get<InvoiceApi>(`/invoices/${data.invoice_id}`),
      listApiCourses(),
    ]);
    const course = courses.find((item) => item.id === enrollmentResponse.data.course_id);
    return {
      id: Number(learner.id), fullName: String(learner.full_name), phone: String(learner.phone),
      email: String(learner.email ?? ''), course: course?.name ?? 'Course enrolled', status: 'active',
      lessonsCompleted: data.balance.consumed, lessonsTotal: data.balance.total,
      balanceDue: amount(invoiceResponse.data.total_amount) - amount(invoiceResponse.data.amount_paid),
    };
  }
  const item = enquiries.find((enquiry) => enquiry.id === id);
  if (!item) throw new Error('Enquiry not found.');
  if (item.status === 'lost') throw new Error('A lost enquiry cannot be converted.');
  if (item.convertedLearnerId) {
    const existing = learners.find((learner) => learner.id === item.convertedLearnerId);
    if (existing) return existing;
  }
  if (item.status !== 'trial_done') throw new Error('Mark the trial as complete before converting this enquiry.');
  const prices: Record<string, { fee: number; governmentFee: number; lessons: number }> = {
    'Car Learner Course': { fee: 7500, governmentFee: 0, lessons: 20 },
    'Car + Licence Course': { fee: 10500, governmentFee: 0, lessons: 20 },
    'Two-Wheeler Course': { fee: 3500, governmentFee: 0, lessons: 10 },
    'Refresher Lesson': { fee: 700, governmentFee: 0, lessons: 1 },
  };
  const pricing = prices[item.course] ?? prices['Car Learner Course'];
  const cgst = Math.round(pricing.fee * 0.09 * 100) / 100;
  const sgst = Math.round((pricing.fee * 0.18 - cgst) * 100) / 100;
  const total = pricing.fee + cgst + sgst + pricing.governmentFee;
  const learnerId = Math.max(0, ...learners.map((learner) => learner.id)) + 1;
  const learner: Learner = { id: learnerId, fullName: item.fullName, phone: item.phone, email: '', course: item.course, status: 'active', lessonsCompleted: 0, lessonsTotal: pricing.lessons, balanceDue: total };
  const invoiceId = Math.max(0, ...invoices.map((invoice) => invoice.id)) + 1;
  const invoice: Invoice = { id: invoiceId, number: `FG/2026-27/${String(invoiceId).padStart(6, '0')}`, learnerId, learnerName: item.fullName, issuedAt: new Date().toISOString(), dueAt: new Date(Date.now() + 7 * 86400000).toISOString(), courseFee: pricing.fee, cgst, sgst, governmentFee: pricing.governmentFee, total, paid: 0, status: 'unpaid' };
  learners = [learner, ...learners];
  invoices = [invoice, ...invoices];
  enquiries = enquiries.map((enquiry) => enquiry.id === id ? { ...enquiry, status: 'converted', convertedLearnerId: learnerId } : enquiry);
  return learner;
}
