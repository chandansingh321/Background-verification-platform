import { z } from "zod";

export const applicationSchema = z.object({
  first_name: z
    .string()
    .trim()
    .min(1, "Enter a first name.")
    .max(80)
    .regex(/^[A-Za-z][A-Za-z .'-]*$/, "Use letters, spaces, apostrophes, or hyphens."),
  last_name: z
    .string()
    .trim()
    .min(1, "Enter a last name.")
    .max(80)
    .regex(/^[A-Za-z][A-Za-z .'-]*$/, "Use letters, spaces, apostrophes, or hyphens."),
  email: z.string().trim().email("Enter a valid email address."),
  phone: z.string().trim().regex(/^(\+91[\s-]?)?[6-9]\d{9}$/, "Enter a 10-digit mobile number."),
});

export type ApplicationFormValues = z.infer<typeof applicationSchema>;

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(8, "Password must be at least 8 characters."),
});

export type LoginFormValues = z.infer<typeof loginSchema>;

function mobileNumberIssue(countryCode: string, raw: string): string | null {
  const digits = raw.replace(/\D/g, "");
  const code = countryCode.replace(/\D/g, "");
  // The country is already chosen, so a number that still starts with it is the wrong field.
  if (code && digits.startsWith(code) && digits.length > code.length + 5) {
    return "Enter the mobile number without the country code.";
  }
  if (countryCode === "+91" && !/^[6-9]\d{9}$/.test(digits)) {
    return "Enter a 10-digit mobile number starting with 6, 7, 8, or 9.";
  }
  if (countryCode !== "+91" && !/^\d{6,14}$/.test(digits)) {
    return "Enter the mobile number without the country code.";
  }
  return null;
}

const nameField = (label: string) =>
  z
    .string()
    .trim()
    .min(1, `Enter a ${label}.`)
    .max(80)
    .regex(/^[A-Za-z][A-Za-z .'-]*$/, "Use letters, spaces, apostrophes, or hyphens.");

export const registerSchema = z
  .object({
    first_name: nameField("first name"),
    last_name: nameField("last name"),
    email: z.string().trim().email("Enter a valid email address."),
    country_code: z.string().regex(/^\+\d{1,4}$/, "Choose a country code."),
    phone: z.string().trim().min(1, "Enter a mobile number."),
    password: z.string().min(8, "Use at least 8 characters."),
    confirm_password: z.string().min(1, "Confirm your password."),
  })
  .superRefine((values, context) => {
    const issue = mobileNumberIssue(values.country_code, values.phone);
    if (issue) {
      context.addIssue({
        code: "custom",
        path: ["phone"],
        message: issue,
      });
    }
    if (values.password !== values.confirm_password) {
      context.addIssue({
        code: "custom",
        path: ["confirm_password"],
        message: "Passwords do not match.",
      });
    }
  });

export type RegisterFormValues = z.infer<typeof registerSchema>;

export const phoneSchema = z.object({
  phone: z.string().trim().regex(/^(\+91[\s-]?)?[6-9]\d{9}$/, "Enter a 10-digit mobile number."),
});

export const otpSchema = z.object({
  code: z.string().trim().regex(/^\d{6}$/, "Enter the 6-digit code."),
});
