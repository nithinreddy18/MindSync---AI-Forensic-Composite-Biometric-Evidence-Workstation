import React from "react";
import {
  ShieldCheck,
  ShieldAlert,
  CheckCircle2,
  RefreshCw,
  FileSpreadsheet,
  ArrowRight,
  Lock,
} from "lucide-react";
import { AuditLogEntry, AuditVerificationResult } from "../api";
import { LanguageCode, TRANSLATIONS } from "../i18n";

interface AuditLogPanelProps {
  logs: AuditLogEntry[];
  verification: AuditVerificationResult | null;
  isVerifying: boolean;
  language: LanguageCode;
  onVerifyChain: () => void;
}

const ACTION_BADGE_STYLES: Record<string, string> = {
  CASE_CREATED: "bg-cyan-500/15 text-cyan-300 border-cyan-500/40",
  CASE_ACCESSED: "bg-slate-800 text-slate-300 border-slate-700",
  SKETCH_GENERATED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  FEATURE_INPAINTED: "bg-teal-500/15 text-teal-300 border-teal-500/40",
  MODE_TOGGLED: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  HIGH_RES_EXPORTED: "bg-purple-500/15 text-purple-300 border-purple-500/40",
};

const ACTION_READABLE_LABELS: Record<string, string> = {
  CASE_CREATED: "Case File Created",
  CASE_ACCESSED: "Case Viewed / Accessed",
  SKETCH_GENERATED: "Full Composite Generated",
  FEATURE_INPAINTED: "Localized Feature Refined",
  MODE_TOGGLED: "Sketch / Photo Mode Switched",
  HIGH_RES_EXPORTED: "4K Police Dossier Exported",
};

function summarizeMetadata(meta: Record<string, unknown>): string {
  if (!meta || Object.keys(meta).length === 0) return "Standard Access";
  const parts: string[] = [];
  if (meta.version) parts.push(`Revision v${meta.version}`);
  if (Array.isArray(meta.target_regions)) {
    parts.push(`Regions: ${meta.target_regions.join(", ")}`);
  }
  if (meta.render_mode) parts.push(`Mode: ${meta.render_mode}`);
  if (meta.resolution) parts.push(`Res: ${meta.resolution}`);
  if (meta.inference_ms) parts.push(`${(Number(meta.inference_ms) / 1000).toFixed(1)}s`);
  if (meta.seed) parts.push(`Seed #${meta.seed}`);
  return parts.length > 0 ? parts.join(" • ") : JSON.stringify(meta);
}

export const AuditLogPanel: React.FC<AuditLogPanelProps> = ({
  logs,
  verification,
  isVerifying,
  language,
  onVerifyChain,
}) => {
  const t = TRANSLATIONS[language];
  const chronological = [...logs].reverse();

  return (
    <section className="glass-panel rounded-2xl overflow-hidden">
      {/* Step 4 Header Bar */}
      <div className="px-5 py-3.5 border-b border-slate-800/90 bg-slate-950/80 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-purple-500/15 border border-purple-400/40 flex items-center justify-center text-purple-300 font-mono text-xs font-extrabold">
            04
          </div>
          <div>
            <h2 className="text-xs sm:text-sm font-bold text-white">
              {t.auditChainTitle}
            </h2>
            <p className="text-[11px] text-slate-400">
              Tamper-evident blockchain-style ledger: every officer view, voice update, and 4K export is sealed with a SHA-256 hash link
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {verification && (
            <div
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border text-xs font-bold ${
                verification.verified
                  ? "bg-emerald-500/15 border-emerald-400/50 text-emerald-300"
                  : "bg-rose-500/15 border-rose-400/50 text-rose-300"
              }`}
            >
              {verification.verified ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              ) : (
                <ShieldAlert className="w-4 h-4 text-rose-400" />
              )}
              <span>
                {verification.verified
                  ? `${t.chainVerified} (${verification.total_records} Blocks)`
                  : `Tamper Detected at Block #${verification.tampered_record_id}`}
              </span>
            </div>
          )}

          <button
            type="button"
            disabled={isVerifying}
            onClick={onVerifyChain}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold bg-gradient-to-r from-cyan-500/20 to-emerald-500/20 hover:from-cyan-500/30 hover:to-emerald-500/30 text-cyan-300 border border-cyan-400/40 transition disabled:opacity-50"
          >
            {isVerifying ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
            )}
            <span>{t.verifyChainBtn}</span>
          </button>
        </div>
      </div>

      {/* Visual Cryptographic Hash Block Explorer Strip */}
      {chronological.length > 0 && (
        <div className="px-5 py-3 bg-slate-950/90 border-b border-slate-800/80 overflow-x-auto">
          <div className="flex items-center gap-2 min-w-max">
            <div className="px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 font-mono text-[10px] text-slate-400 flex items-center gap-1.5">
              <Lock className="w-3 h-3 text-cyan-400" />
              <span>GENESIS (0000...0000)</span>
            </div>
            {chronological.slice(-6).map((block) => (
              <React.Fragment key={block.id}>
                <ArrowRight className="w-3.5 h-3.5 text-cyan-500/60 shrink-0" />
                <div className="px-3 py-1.5 rounded-xl bg-slate-900/90 border border-emerald-500/30 flex items-center gap-2">
                  <span className="font-mono text-[10px] font-bold text-cyan-300">
                    #{block.id}
                  </span>
                  <span className="text-[10px] font-semibold text-slate-200">
                    {block.action.replace("_", " ")}
                  </span>
                  <span className="font-mono text-[10px] text-emerald-400 bg-slate-950 px-1.5 py-0.5 rounded">
                    {block.current_hash.slice(0, 8)}...
                  </span>
                </div>
              </React.Fragment>
            ))}
          </div>
        </div>
      )}

      {/* Audit Trail Table */}
      <div className="overflow-x-auto max-h-64">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="bg-slate-950/95 text-slate-400 text-[11px] border-b border-slate-800">
              <th className="py-2.5 px-4">Block</th>
              <th className="py-2.5 px-4">Timestamp (UTC)</th>
              <th className="py-2.5 px-4">Authenticated Officer</th>
              <th className="py-2.5 px-4">Forensic Event</th>
              <th className="py-2.5 px-4">Evidence Summary</th>
              <th className="py-2.5 px-4 font-mono">Parent Hash</th>
              <th className="py-2.5 px-4 font-mono">Block SHA-256 Hash</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {logs.map((entry) => {
              const badgeStyle =
                ACTION_BADGE_STYLES[entry.action] ||
                "bg-slate-800 text-slate-200 border-slate-700";
              return (
                <tr key={entry.id} className="hover:bg-slate-950/50 transition">
                  <td className="py-2.5 px-4 font-mono text-slate-300 font-bold">
                    #{entry.id}
                  </td>
                  <td className="py-2.5 px-4 font-mono text-slate-300 whitespace-nowrap">
                    {new Date(entry.timestamp_utc).toISOString().replace("T", " ").slice(0, 19)}Z
                  </td>
                  <td className="py-2.5 px-4">
                    <div className="text-cyan-300 font-semibold">
                      [{entry.officer_badge}] {entry.officer_name}
                    </div>
                    <div className="text-[11px] text-slate-500">{entry.officer_role}</div>
                  </td>
                  <td className="py-2.5 px-4">
                    <span
                      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-semibold border ${badgeStyle}`}
                    >
                      <FileSpreadsheet className="w-3 h-3" />
                      {ACTION_READABLE_LABELS[entry.action] || entry.action}
                    </span>
                  </td>
                  <td className="py-2.5 px-4 max-w-xs truncate text-xs text-slate-200 font-medium">
                    {summarizeMetadata(entry.metadata)}
                  </td>
                  <td className="py-2.5 px-4 font-mono text-[11px] text-slate-500">
                    {entry.previous_hash.slice(0, 14)}...
                  </td>
                  <td className="py-2.5 px-4 font-mono text-[11px] text-emerald-400 font-bold">
                    {entry.current_hash.slice(0, 18)}...
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
};
