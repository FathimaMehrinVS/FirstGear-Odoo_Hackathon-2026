import { apiClient, withMocks } from '@/shared/api/api-client';
import type { Page } from '@/shared/types/common';
import type { Enquiry, Invoice, Learner, PaymentMethod } from '../types';
import { demoEnquiries, demoInvoices, demoLearners } from '../mocks/front-office';

type CourseApi = { id: number; code: string; name: string; price: string; lesson_count: number | null };
type EnquiryApi = {
  id: number; full_name: string; phone: string; source: string; course_id: number | null;
  status: Enquiry['status']; follow_up_on: string | null; learner_id: number | null; created_at: string;
};

const sourceToApi: Record<Enquiry['source'], string> = {
  WhatsApp: 'whatsapp', 'Walk-in': 'walk_in', 'Phone call': 'call', Website: 'call', Referral: 'call',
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
  if (!withMocks()) return (await apiClient.get<Page<Learner>>('/learners', { params: { search } })).data;
  const term = search.trim().toLowerCase();
  const items = learners.filter((item) => !term || item.fullName.toLowerCase().includes(term) || item.phone.includes(term));
  return { items, total: items.length };
}

export async function getLearner(id: number): Promise<Learner> {
  if (!withMocks()) return (await apiClient.get<Learner>(`/learners/${id}`)).data;
  const learner = learners.find((item) => item.id === id);
  if (!learner) throw new Error('Learner not found.');
  return learner;
}

export async function listInvoices(): Promise<Page<Invoice>> {
  if (!withMocks()) return (await apiClient.get<Page<Invoice>>('/invoices')).data;
  return { items: invoices, total: invoices.length };
}

export async function getInvoice(id: number): Promise<Invoice> {
  if (!withMocks()) return (await apiClient.get<Invoice>(`/invoices/${id}`)).data;
  const invoice = invoices.find((item) => item.id === id);
  if (!invoice) throw new Error('Invoice not found.');
  return invoice;
}

export async function recordPayment(id: number, amount: number, method: PaymentMethod, reference?: string): Promise<Invoice> {
  if (!withMocks()) return (await apiClient.post<Invoice>(`/invoices/${id}/payments`, { amount, method, reference }, { headers: { 'Idempotency-Key': crypto.randomUUID() } })).data;
  const index = invoices.findIndex((item) => item.id === id);
  if (index < 0) throw new Error('Invoice not found.');
  const invoice = invoices[index];
  if (amount <= 0 || amount > invoice.total - invoice.paid) throw new Error('Enter an amount up to the remaining balance.');
  const paid = invoice.paid + amount;
  const status = paid >= invoice.total ? 'paid' : 'partially_paid';
  invoices[index] = { ...invoice, paid, status };
  learners = learners.map((learner) => learner.id === invoice.learnerId ? { ...learner, balanceDue: Math.max(0, learner.balanceDue - amount) } : learner);
  return invoices[index];
}

export function listMockLearners() { return learners; }
export function listMockInvoices() { return invoices; }

export async function getParentView(token: string) {
  if (!withMocks()) return (await apiClient.get<import('../types').ParentSummary>(`/parent/${token}`)).data;
  if (token !== 'demo-parent') throw new Error('This parent link is invalid or has expired.');
  const learner = learners[0];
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
    const { data } = await apiClient.post<{ learner_id: number }>(`/enquiries/${id}/convert`, {});
    const learner = (await apiClient.get<Record<string, unknown>>(`/learners/${data.learner_id}`)).data;
    return {
      id: Number(learner.id), fullName: String(learner.full_name), phone: String(learner.phone),
      email: String(learner.email ?? ''), course: 'Course enrolled', status: 'active',
      lessonsCompleted: 0, lessonsTotal: 0, balanceDue: 0,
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
