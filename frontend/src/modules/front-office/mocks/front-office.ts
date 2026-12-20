import type { Enquiry, Invoice, Learner } from '../types';

export const demoEnquiries: Enquiry[] = [
  { id: 101, fullName: 'Aisha Khan', phone: '+91 98765 43210', email: '', course: 'Car Learner Course', source: 'WhatsApp', status: 'trial_scheduled', createdAt: '2026-12-19T04:45:00Z', followUpAt: '2026-12-20T05:00:00Z' },
  { id: 102, fullName: 'Rohan Mehta', phone: '+91 98220 11223', email: '', course: 'Two-Wheeler Course', source: 'Walk-in', status: 'new', createdAt: '2026-12-19T05:45:00Z' },
  { id: 103, fullName: 'Sara Patel', phone: '+91 97654 21098', email: '', course: 'Car Learner Course', source: 'Phone call', status: 'contacted', createdAt: '2026-12-18T09:15:00Z', followUpAt: '2026-12-20T04:30:00Z' },
  { id: 104, fullName: 'Kabir Desai', phone: '+91 98810 33002', email: '', course: 'Refresher Lesson', source: 'Phone call', status: 'trial_done', createdAt: '2026-12-17T08:00:00Z' },
  { id: 105, fullName: 'Mira Joshi', phone: '+91 98123 40055', email: '', course: 'Car Learner Course', source: 'Phone call', status: 'new', createdAt: '2026-12-16T07:30:00Z' },
];

export const demoLearners: Learner[] = [
  { id: 18, fullName: 'Aisha Khan', phone: '+91 98765 43210', email: 'aisha.khan@example.com', course: 'Car Learner Course', status: 'active', lessonsCompleted: 14, lessonsTotal: 20, balanceDue: 4425, nextLesson: '2026-12-20T02:15:00Z' },
  { id: 21, fullName: 'Rohan Mehta', phone: '+91 98220 11223', email: 'rohan.mehta@example.com', course: 'Two-Wheeler Course', status: 'active', lessonsCompleted: 7, lessonsTotal: 10, balanceDue: 0, nextLesson: '2026-12-20T04:00:00Z' },
  { id: 25, fullName: 'Sara Patel', phone: '+91 97654 21098', email: 'sara.patel@example.com', course: 'Car Learner Course', status: 'completed', lessonsCompleted: 20, lessonsTotal: 20, balanceDue: 0 },
  { id: 28, fullName: 'Kabir Desai', phone: '+91 98810 33002', email: 'kabir.desai@example.com', course: 'Refresher Lesson', status: 'active', balanceDue: 826 },
];

export const demoInvoices: Invoice[] = [
  { id: 401, number: 'FG/2026-27/000124', learnerId: 18, learnerName: 'Aisha Khan', issuedAt: '2026-12-18T06:30:00Z', dueAt: '2026-12-25T18:30:00Z', courseFee: 7500, cgst: 675, sgst: 675, governmentFee: 0, total: 8850, paid: 4425, status: 'partially_paid' },
  { id: 402, number: 'FG/2026-27/000123', learnerId: 21, learnerName: 'Rohan Mehta', issuedAt: '2026-12-16T08:00:00Z', dueAt: '2026-12-23T18:30:00Z', courseFee: 3500, cgst: 315, sgst: 315, governmentFee: 0, total: 4130, paid: 4130, status: 'paid' },
  { id: 403, number: 'FG/2026-27/000122', learnerId: 28, learnerName: 'Kabir Desai', issuedAt: '2026-12-11T05:30:00Z', dueAt: '2026-12-18T18:30:00Z', courseFee: 700, cgst: 63, sgst: 63, governmentFee: 0, total: 826, paid: 0, status: 'overdue' },
];
