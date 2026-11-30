import type { Locale } from "@/i18n/routing";

/** "1300.50" -> "1 300,50 ₽" (format depends on the locale). The price comes from the API as a string. */
export function formatPrice(
  price: string,
  locale: Locale,
  currency: string,
): string {
  return new Intl.NumberFormat(locale, { style: "currency", currency }).format(
    Number(price),
  );
}
