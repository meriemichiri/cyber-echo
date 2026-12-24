import React from "react";
import { AlertTriangle, Info, Loader2 } from "lucide-react";

export const SEVERITY_COLORS: Record<string, string> = {
  Critical: "#14f1c8",
  High: "#06b6d4",
  Medium: "#10b981",
  Low: "#0f766e",
};

export function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, { wrap: string; dot: string }> = {
    Critical: {
      wrap: "bg-rose-500/10 text-rose-300 border-rose-500/30",
      dot: "bg-rose-400 shadow-[0_0_8px_#fb7185]",
    },
    High: {
      wrap: "bg-amber-500/10 text-amber-300 border-amber-500/30",
      dot: "bg-amber-400 shadow-[0_0_8px_#fbbf24]",
    },
    Medium: {
      wrap: "bg-teal-500/10 text-teal-300 border-teal-500/30",
      dot: "bg-teal-400",
    },
    Low: {
      wrap: "bg-emerald-500/10 text-emerald-300 border-emerald-500/25",
      dot: "bg-emerald-400",
    },
  };
  const s = styles[severity] ?? {
    wrap: "bg-slate-800/60 text-slate-300 border-slate-700",
    dot: "bg-slate-400",
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${s.wrap}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
      {severity}
    </span>
  );
}

export function DatasetSourceBadge({ source }: { source: string }) {
  const labels: Record<string, { text: string; cls: string }> = {
    synthetic: {
      text: "Synthetic",
      cls: "bg-cyan-500/10 text-cyan-300 border-cyan-500/30",
    },
    lanl: {
      text: "Real LANL",
      cls: "bg-emerald-400/15 text-emerald-300 border-emerald-400/35",
    },
    custom: {
      text: "Custom",
      cls: "bg-amber-500/10 text-amber-300 border-amber-500/30",
    },
  };
  const cfg = labels[source] ?? {
    text: source,
    cls: "bg-slate-800/60 text-slate-300 border-slate-700",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border ${cfg.cls}`}>
      {cfg.text}
    </span>
  );
}

export function LoadingState({ label = "Loading CYBER ECHO telemetry..." }: { label?: string }) {
  return (
    <div className="ce-card flex items-center justify-center gap-3 py-16 text-teal-200/70 rounded-2xl">
      <Loader2 className="w-5 h-5 animate-spin text-[#14f1c8]" />
      <span className="text-sm font-medium tracking-wide">{label}</span>
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex items-center justify-between gap-4 p-4 rounded-2xl bg-rose-950/35 border border-rose-500/35 text-rose-200">
      <div className="flex items-center gap-3">
        <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0" />
        <div className="text-sm">{message}</div>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-3 py-1.5 text-xs font-medium rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/35 transition cursor-pointer"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="ce-card flex flex-col items-center justify-center text-center py-14 px-6 rounded-2xl">
      <div className="w-11 h-11 rounded-full bg-[#14f1c8]/10 border border-[#14f1c8]/30 flex items-center justify-center mb-3">
        <Info className="w-5 h-5 text-[#14f1c8]" />
      </div>
      <h3 className="text-base font-semibold text-emerald-50">{title}</h3>
      <p className="text-sm text-slate-400 mt-1 max-w-lg">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function KpiCard({
  label,
  value,
  sublabel,
  icon,
  featured = false,
  accent = "text-emerald-50",
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  icon?: React.ReactNode;
  featured?: boolean;
  accent?: string;
}) {
  return (
    <div
      className={`rounded-2xl p-4 flex flex-col items-center text-center transition ${
        featured ? "ce-card-featured" : "ce-card hover:border-[#14f1c8]/25"
      }`}
    >
      {icon && (
        <div
          className={`w-8 h-8 rounded-full flex items-center justify-center mb-2.5 border ${
            featured
              ? "bg-[#14f1c8]/15 border-[#14f1c8]/40 text-[#14f1c8]"
              : "bg-white/5 border-white/10 text-teal-300/80"
          }`}
        >
          {icon}
        </div>
      )}
      <div className="text-xs font-medium text-slate-400 tracking-wide">{label}</div>
      <div className={`text-2xl font-bold mt-1 tabular-nums ${accent}`}>{value}</div>
      {sublabel && <div className="text-[11px] text-teal-200/60 mt-2">{sublabel}</div>}
    </div>
  );
}
