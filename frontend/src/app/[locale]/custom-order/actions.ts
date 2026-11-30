"use server";

import { hasLocale } from "next-intl";
import { getTranslations } from "next-intl/server";

import { routing } from "@/i18n/routing";
import { getApi } from "@/lib/api/client";
import { type ErrorCode, mapValidationErrors } from "@/lib/lead-errors";
import {
  FIELD_NAMES,
  type FieldName,
  type LeadFormState,
} from "@/lib/lead-form";

// Take only our own fields: FormData also contains internal React fields ($ACTION_...)
function readValues(formData: FormData): Partial<Record<FieldName, string>> {
  const values: Partial<Record<FieldName, string>> = {};
  for (const name of FIELD_NAMES) {
    const value = formData.get(name);
    values[name] = typeof value === "string" ? value : "";
  }
  return values;
}

export async function createLead(
  _prev: LeadFormState,
  formData: FormData,
): Promise<LeadFormState> {
  // The locale comes from a hidden form field: a Server Action has no [locale]
  // route param to derive it from.
  const rawLocale = formData.get("locale");
  const locale = hasLocale(routing.locales, rawLocale)
    ? rawLocale
    : routing.defaultLocale;
  const t = await getTranslations({ locale, namespace: "customOrder" });
  const values = readValues(formData);

  const servings = Number(values.servings);
  const body = {
    name: values.name ?? "",
    phone: values.phone ?? "",
    // empty string = "not filled in": do not send the field at all
    email: values.email || undefined,
    desired_date: values.desired_date || undefined,
    servings:
      values.servings && Number.isFinite(servings) ? servings : undefined,
    budget: values.budget || undefined, // as a string to keep precision
    decor: values.decor || undefined,
    comment: values.comment || undefined,
    design_description: values.design_description || undefined,
  };

  const failed = (fieldErrors = {}): LeadFormState => ({
    status: "error",
    message: Object.keys(fieldErrors).length ? undefined : t("errors.general"),
    fieldErrors,
    values,
  });

  try {
    const { response, error } = await getApi().POST("/leads", { body });

    if (response.ok) return { status: "success" };

    if (response.status === 422 && Array.isArray(error?.detail)) {
      const { fieldErrors, hasUnmapped } = mapValidationErrors(
        error.detail,
        (code: ErrorCode, params) => t(`errors.${code}`, params),
      );
      const result = failed(fieldErrors);
      // there were non-field errors (or none we recognize): add a general message
      if (hasUnmapped && result.status === "error") {
        result.message = t("errors.general");
      }
      return result;
    }

    return failed(); // 500, 429, etc.
  } catch (cause) {
    // backend is unreachable
    console.error("createLead: request failed", cause);
    return failed();
  }
}
