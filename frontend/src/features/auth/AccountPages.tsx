import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";

import { Button } from "@/components/common/Button";
import { Select } from "@/components/common/Select";
import { PasswordField } from "@/components/ui/PasswordField";
import { TextField } from "@/components/ui/TextField";
import { COUNTRY_CODES } from "@/constants/countries";
import { useApplicantSession } from "@/hooks/useApplicantSession";
import { AuthScreen } from "@/layouts/AuthScreen";
import { loginSchema, registerSchema, type LoginFormValues, type RegisterFormValues } from "@/schemas/forms";
import { errorMessage } from "@/services/http";
import { loginAccount, registerAccount } from "@/services/records";

const applicantPoints = [
  "Register once with your name, email, and mobile number.",
  "Upload identity, address, and education documents after you sign in.",
  "Come back with the same email to see the examiner’s decision.",
];

export function LoginPage() {
  const navigate = useNavigate();
  const { signIn } = useApplicantSession();
  const form = useForm<LoginFormValues>({ resolver: zodResolver(loginSchema) });

  async function onSubmit(values: LoginFormValues) {
    try {
      const result = await loginAccount(values.email, values.password);
      signIn(result.access_token, `${result.user.first_name} ${result.user.last_name}`);
      await navigate("/");
    } catch (error: unknown) {
      form.setError("root", { message: errorMessage(error) });
    }
  }

  return (
    <AuthScreen
      eyebrow="Applicant"
      title="Sign in to your application"
      description="Use the email and password from registration. Examiner review stays on a separate sign-in."
      points={applicantPoints}
    >
      <h2 className="text-xl font-semibold tracking-tight">Welcome back</h2>
      <p className="mt-1 text-sm text-muted">Enter the email address you registered with.</p>
      <form className="mt-6 space-y-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
        <TextField label="Email" type="email" autoComplete="email" {...form.register("email")} error={form.formState.errors.email?.message} />
        <PasswordField label="Password" autoComplete="current-password" {...form.register("password")} error={form.formState.errors.password?.message} />
        {form.formState.errors.root ? <p className="text-sm text-danger">{form.formState.errors.root.message}</p> : null}
        <Button className="w-full" type="submit" disabled={form.formState.isSubmitting}>
          Sign in
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        New here?{" "}
        <Link className="font-medium text-accent" to="/register">
          Create an account
        </Link>
      </p>
      <p className="mt-2 text-sm text-muted">
        <Link className="font-medium text-accent" to="/admin/login">
          Examiner sign in
        </Link>
      </p>
    </AuthScreen>
  );
}

export function RegisterPage() {
  const navigate = useNavigate();
  const { signIn } = useApplicantSession();
  const form = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { country_code: "+91" },
  });

  async function onSubmit(values: RegisterFormValues) {
    try {
      const result = await registerAccount({
        first_name: values.first_name,
        last_name: values.last_name,
        email: values.email,
        country_code: values.country_code,
        phone: values.phone,
        password: values.password,
      });
      signIn(result.access_token, `${result.user.first_name} ${result.user.last_name}`);
      await navigate("/");
    } catch (error: unknown) {
      form.setError("root", { message: errorMessage(error) });
    }
  }

  return (
    <AuthScreen
      eyebrow="Applicant"
      title="Create your account"
      description="A few details are enough. You will use them on every document you submit."
      points={applicantPoints}
    >
      <h2 className="text-xl font-semibold tracking-tight">Register</h2>
      <p className="mt-1 text-sm text-muted">Name, email, mobile number, and a password.</p>
      <form className="mt-6 space-y-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="First name" autoComplete="given-name" {...form.register("first_name")} error={form.formState.errors.first_name?.message} />
          <TextField label="Last name" autoComplete="family-name" {...form.register("last_name")} error={form.formState.errors.last_name?.message} />
        </div>
        <TextField label="Email" type="email" autoComplete="email" {...form.register("email")} error={form.formState.errors.email?.message} />
        <div className="grid grid-cols-[9.5rem_1fr] gap-3">
          <Select label="Country code" options={COUNTRY_CODES} {...form.register("country_code")} />
          <TextField
            label="Mobile number"
            inputMode="numeric"
            autoComplete="tel-national"
            placeholder="9876543210"
            {...form.register("phone")}
            error={form.formState.errors.phone?.message}
          />
        </div>
        <PasswordField label="Password" autoComplete="new-password" {...form.register("password")} error={form.formState.errors.password?.message} />
        <PasswordField
          label="Confirm password"
          autoComplete="new-password"
          {...form.register("confirm_password")}
          error={form.formState.errors.confirm_password?.message}
        />
        {form.formState.errors.root ? <p className="text-sm text-danger">{form.formState.errors.root.message}</p> : null}
        <Button className="w-full" type="submit" disabled={form.formState.isSubmitting}>
          Create account
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        Already registered?{" "}
        <Link className="font-medium text-accent" to="/login">
          Sign in
        </Link>
      </p>
    </AuthScreen>
  );
}
