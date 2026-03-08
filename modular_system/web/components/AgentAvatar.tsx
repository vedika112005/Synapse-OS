import { cn } from "@/lib/utils";

type AgentRole = "Librarian" | "Auditor" | "Secretary" | "Partner";

const ROLE_ICON: Record<AgentRole, string> = {
  Librarian: "🔍",
  Auditor: "⚖️",
  Secretary: "📝",
  Partner: "🧠"
};

const ROLE_COLOR: Record<AgentRole, string> = {
  Librarian: "bg-sky-50 text-sky-700 border-sky-100",
  Auditor: "bg-amber-50 text-amber-800 border-amber-100",
  Secretary: "bg-indigo-50 text-indigo-700 border-indigo-100",
  Partner: "bg-emerald-50 text-emerald-700 border-emerald-100"
};

interface AgentAvatarProps {
  role: AgentRole;
  active?: boolean;
}

export function AgentAvatar({ role, active }: AgentAvatarProps) {
  return (
    <div
      className={cn(
        "inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium",
        ROLE_COLOR[role],
        active && "ring-2 ring-emerald-400/60 ring-offset-2 ring-offset-white"
      )}
    >
      <span className="text-base leading-none">{ROLE_ICON[role]}</span>
      <span>{role}</span>
    </div>
  );
}

