import type { Enquiry, Invoice, Learner } from '../types';

export const demoEnquiries: Enquiry[] = [
  { id: 101, fullName: 'Aisha Khan', phone: '+91 98765 43210', course: 'Car learner course', source: 'WhatsApp', status: 'trial_scheduled', createdAt: '2026-12-19T04:45:00Z', followUpAt: '2026-12-20T05:00:00Z' },
  { id: 102, fullName: 'Rohan Mehta', phone: '+91 98220 11223', course: 'Two-wheeler course', source: 'Walk-in', status: 'new', createdAt: '2026-12-19T05:45:00Z' },
  { id: 103, fullName: 'Sara Patel', phone: '+91 97654 21098', course: 'Car learner course', source: 'Phone call', status: 'contacted', createdAt: '2026-12-18T09:15:00Z', followUpAt: '2026-12-20T04:30:00Z' },
  { id: 104, fullName: 'Kabir Desai', phone: '+91 98810 33002', course: 'Refresher course', source: 'Referral', status: 'trial_done', createdAt: '2026-12-17T08:00:00Z' },
  { id: 105, fullName: 'Mira Joshi', phone: '+91 98123 40055', course: 'Car learner course', source: 'Website', status: 'new', createdAt: '2026-12-16T07:30:00Z' },
];

export const demoLearners: Learner[] = [
  { id: 18, fullName: 'Aisha Khan', phone: '+91 98765 43210', email: 'aisha.khan@example.com', course: 'Car learner course', status: 'active', lessonsCompleted: 14, lessonsTotal: 20, balanceDue: 31500, nextLesson: '2026-12-20T02:15:00Z' },
  { id: 21, fullName: 'Rohan Mehta', phone: '+91 98220 11223', email: 'rohan.mehta@example.com', course: 'Two-wheeler course', status: 'active', lessonsCompleted: 7, lessonsTotal: 15, balanceDue: 0, nextLesson: '2026-12-20T04:00:00Z' },
  { id: 25, fullName: 'Sara Patel', phone: '+91 97654 21098', email: 'sara.patel@example.com', course: 'Car learner course', status: 'completed', lessonsCompleted: 20, lessonsTotal: 20, balanceDue: 0 },
  { id: 28, fullName: 'Kabir Desai', phone: '+91 98810 33002', email: 'kabir.desai@example.com', course: 'Refresher course', status: 'active', lessonsCompleted: 3, lessonsTotal: 8, balanceDue: 4500 },
];

export const demoInvoices: Invoice[] = [
  { id: 401, number: 'FG/2026-27/000124', learnerId: 18, learnerName: 'Aisha Khan', issuedAt: '2026-12-18T06:30:00Z', dueAt: '2026-12-25T18:30:00Z', courseFee: 10500, cgst: 945, sgst: 945, governmentFee: 0, total: 12390, paid: 6195, status: 'partially_paid' },
  { id: 402, number: 'FG/2026-27/000123', learnerId: 21, learnerName: 'Rohan Mehta', issuedAt: '2026-12-16T08:00:00Z', dueAt: '2026-12-23T18:30:00Z', courseFee: 7000, cgst: 630, sgst: 630, governmentFee: 500, total: 8760, paid: 8760, status: 'paid' },
  { id: 403, number: 'FG/2026-27/000122', learnerId: 28, learnerName: 'Kabir Desai', issuedAt: '2026-12-11T05:30:00Z', dueAt: '2026-12-18T18:30:00Z', courseFee: 4500, cgst: 405, sgst: 405, governmentFee: 0, total: 5310, paid: 0, status: 'overdue' },
];
