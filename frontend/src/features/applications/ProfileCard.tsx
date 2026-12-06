import type { AccountProfile } from "@/types/records";

interface ProfileCardProps {
  user: AccountProfile;
}

interface DetailProps {
  label: string;
  value: string;
}

function Detail({ label, value }: DetailProps) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-sm font-medium">{value}</dd>
    </div>
  );
}

export function ProfileCard({ user }: ProfileCardProps) {
  return (
    <section className="rounded-xl bg-white p-5 ring-1 ring-line">
      <h2 className="text-sm font-semibold">Your details</h2>
      <dl className="mt-4 grid gap-4 sm:grid-cols-2">
        <Detail label="Name" value={`${user.first_name} ${user.last_name}`} />
        <Detail label="Email" value={user.email} />
        <Detail label="Phone" value={user.phone} />
      </dl>
    </section>
  );
}
