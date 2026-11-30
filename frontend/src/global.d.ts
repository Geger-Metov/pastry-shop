import type { routing } from "@/i18n/routing";
import type messages from "../messages/ru.json";

// Types next-intl: getLocale() returns "ru" | "en" | "fr", and t("key") is checked
// against messages/ru.json (a typo in a key is a compile error).
declare module "next-intl" {
  interface AppConfig {
    Locale: (typeof routing.locales)[number];
    Messages: typeof messages;
  }
}
