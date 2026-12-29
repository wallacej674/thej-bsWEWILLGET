/** Small presentation pieces shared by the Huddle page's reviews and check-ins. */
import { useId } from "react";
import { LayoutGroup, motion } from "motion/react";
import { avatarColor, initials } from "../members/avatar";

/** A person's usual initials and colour. A ring marks a published check-in. */
export function Avatar({ id, name, size = 36, ring = false }: { id: string; name: string; size?: number; ring?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-flex flex-none items-center justify-center rounded-full font-semibold text-white ${
        ring ? "dashboard-glow outline-2 outline-offset-2 outline-success" : ""
      }`}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.36), background: avatarColor(id) }}
    >
      {initials(name)}
    </span>
  );
}

/** A status colour; `live` adds a pulse for something waiting on the viewer. */
export function StatusDot({ className, live = false }: { className: string; live?: boolean }) {
  return (
    <span aria-hidden="true" className="relative inline-flex h-1.5 w-1.5 flex-none">
      {live && <span className={`absolute inset-0 rounded-full opacity-60 motion-safe:animate-ping ${className}`} />}
      <span className={`relative h-1.5 w-1.5 rounded-full ${className}`} />
    </span>
  );
}

/** The app's sliding segmented control, matching the Applications view switch. */
export function Segmented<T extends string>({ label, value, options, onChange }: {
  label: string;
  value: T;
  options: readonly (readonly [T, string])[];
  onChange(value: T): void;
}) {
  const group = useId();
  return (
    <LayoutGroup id={group}>
      <div role="group" aria-label={label} className="inline-flex max-w-full flex-none items-center gap-0.5 rounded-lg border border-border bg-input p-0.5">
        {options.map(([option, text]) => (
          <button
            key={option}
            type="button"
            aria-pressed={value === option}
            onClick={() => onChange(option)}
            className={`relative rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
              value === option ? "text-foreground" : "text-muted-foreground hover:text-foreground"
            }`}
          >
            {value === option && (
              <motion.span
                layoutId="pill"
                className="absolute inset-0 rounded-md bg-card shadow-[var(--shadow-raised)] ring-1 ring-border"
                transition={{ type: "spring", stiffness: 420, damping: 34 }}
              />
            )}
            <span className="relative whitespace-nowrap">{text}</span>
          </button>
        ))}
      </div>
    </LayoutGroup>
  );
}
