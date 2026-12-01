const SYMBOLS: Record<string, string> = { INR: '₹', USD: '$', EUR: '€', GBP: '£', JPY: '¥' };

/** "INR" -> "₹", "USD" -> "$"; unknown codes keep a trailing space ("CHF 10.00"). */
export const currencyPrefix = (currency?: string | null): string => {
  const code = (currency || 'INR').toUpperCase();
  return SYMBOLS[code] ?? `${code} `;
};

export const formatMoney = (
  amount: number | null | undefined,
  currency?: string | null,
  opts: Intl.NumberFormatOptions = { minimumFractionDigits: 2, maximumFractionDigits: 2 },
): string => {
  const code = (currency || 'INR').toUpperCase();
  const locale = code === 'INR' ? 'en-IN' : 'en-US';
  return `${currencyPrefix(code)}${(amount || 0).toLocaleString(locale, opts)}`;
};
