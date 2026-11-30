// Field names match LeadIn from the API: server errors (`loc`) are mapped
// to the right form field by them.
export const FIELD_NAMES = [
  "name",
  "phone",
  "email",
  "desired_date",
  "servings",
  "budget",
  "decor",
  "comment",
  "design_description",
] as const;

export type FieldName = (typeof FIELD_NAMES)[number];

export function isFieldName(value: unknown): value is FieldName {
  return FIELD_NAMES.some((name) => name === value);
}

export type FieldErrors = Partial<Record<FieldName, string>>;

// Action result. User input is returned in `values`,
// otherwise React clears the form after submit.
export type LeadFormState =
  | { status: "idle" }
  | { status: "success" }
  | {
      status: "error";
      message?: string;
      fieldErrors: FieldErrors;
      values: Partial<Record<FieldName, string>>;
    };
