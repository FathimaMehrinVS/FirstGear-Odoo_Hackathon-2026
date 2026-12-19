const tones: Record<string, string> = {
  new: 'blue', contacted: 'violet', trial_scheduled: 'orange', trial_booked: 'orange', trial_done: 'green', converted: 'green',
  lost: 'muted', void: 'muted', active: 'green', enrolled: 'green', completed: 'green', overdue: 'red', unpaid: 'red', partially_paid: 'orange', paid: 'green', pending: 'orange', follow_up_due: 'violet',
};

type StatusBadgeProps = { status: string; label?: string };

export function StatusBadge({ status, label }: StatusBadgeProps) {
  const text = label ?? status.replaceAll('_', ' ');
  return <span className={`status-pill ${tones[status.toLowerCase()] ?? 'muted'} status-capitalize`}>{text}</span>;
}
