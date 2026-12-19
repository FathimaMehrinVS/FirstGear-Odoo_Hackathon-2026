import { apiClient, withMocks } from '@/shared/api/api-client';
import type { Page } from '@/shared/types/common';
import type { Enquiry, Invoice, Learner, PaymentMethod } from '../types';
import { demoEnquiries, demoInvoices, demoLearners } from '../mocks/front-office';

let enquiries = [...demoEnquiries];
let learners = [...demoLearners];
let invoices = [...demoInvoices];

export async function listEnquiries(search = ''): Promise<Page<Enquiry>> {
  if (!withMocks()) return (await apiClient.get<Page<Enquiry>>('/enquiries', { params: { search } })).data;
  const term = search.trim().toLowerCase();
  const items = enquiries.filter((item) => !term || item.fullName.toLowerCase().includes(term) || item.phone.includes(term));
  return { items, total: items.length };
}

export async function createEnquiry(input: Omit<Enquiry, 'id' | 'createdAt'>): Promise<Enquiry> {
  if (!withMocks()) return (await apiClient.post<Enquiry>('/enquiries', input)).data;
  const record: Enquiry = { ...input, id: Date.now(), createdAt: new Date().toISOString() };
  enquiries = [record, ...enquiries];
  return record;
}

export async function updateEnquiryStatus(id: number, status: Enquiry['status']): Promise<Enquiry> {
  if (!withMocks()) return (await apiClient.patch<Enquiry>(`/enquiries/${id}`, { status })).data;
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
