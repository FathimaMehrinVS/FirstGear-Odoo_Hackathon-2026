import { formatMoney } from '@/shared/lib/format';

type MoneyProps = { amount: number | string; muted?: boolean };

export function Money({ amount, muted = false }: MoneyProps) {
  return <span className={muted ? 'money muted-text' : 'money'}>{formatMoney(amount)}</span>;
}
