import React, { useEffect, useState } from "react";
import { Users, UserPlus, Trash2, X, ShieldCheck, Lock, AlertTriangle } from "lucide-react";
import {
  ALL_PERMISSIONS,
  BUILTIN_OFFICER_BADGES,
  OFFICER_PROFILES,
  OfficerProfile,
  forensicApi,
  subscribeOfficerRoster,
} from "../api";

/** React hook returning the live officer roster (re-renders when officers are added/removed). */
export function useOfficerRoster(): OfficerProfile[] {
  const [roster, setRoster] = useState<OfficerProfile[]>(() => [...OFFICER_PROFILES]);
  useEffect(() => subscribeOfficerRoster(() => setRoster([...OFFICER_PROFILES])), []);
  return roster;
}

interface RoleTemplate {
  role: string;
  clearance: string;
  prefix: string;
  permissions: string[];
}

export const ROLE_TEMPLATES: RoleTemplate[] = [
  {
    role: "Lead Investigating Officer",
    clearance: "LEVEL-4 INVESTIGATIONS",
    prefix: "IO",
    permissions: ["create_case", "interview", "inpaint", "geometry", "export_4k", "verify_audit"],
  },
  {
    role: "Forensic Composite Artist",
    clearance: "LEVEL-4 BIO-FORENSICS",
    prefix: "ART",
    permissions: ["interview", "inpaint", "geometry", "export_4k"],
  },
  {
    role: "Field Investigator (Interview Only)",
    clearance: "LEVEL-2 FIELD",
    prefix: "FLD",
    permissions: ["create_case", "interview"],
  },
  {
    role: "Evidence Auditor (Read/Verify)",
    clearance: "LEVEL-3 CHAIN-OF-CUSTODY",
    prefix: "AUD",
    permissions: ["verify_audit", "export_4k"],
  },
  {
    role: "Station Commander (Administrator)",
    clearance: "LEVEL-5 COMMAND",
    prefix: "CMD",
    permissions: ALL_PERMISSIONS.map((p) => p.key),
  },
];

interface Props {
  activeOfficer: OfficerProfile;
  onClose: () => void;
}

export const OfficerManagementPanel: React.FC<Props> = ({ activeOfficer, onClose }) => {
  const roster = useOfficerRoster();
  const [templateIdx, setTemplateIdx] = useState(0);
  const [badge, setBadge] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState(ROLE_TEMPLATES[0].role);
  const [clearance, setClearance] = useState(ROLE_TEMPLATES[0].clearance);
  const [pin, setPin] = useState("");
  const [perms, setPerms] = useState<string[]>(ROLE_TEMPLATES[0].permissions);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    forensicApi.listOfficers().catch(() => undefined);
  }, []);

  const applyTemplate = (idx: number) => {
    const tpl = ROLE_TEMPLATES[idx];
    setTemplateIdx(idx);
    setRole(tpl.role);
    setClearance(tpl.clearance);
    setPerms([...tpl.permissions]);
    if (!badge || ROLE_TEMPLATES.some((t) => badge.startsWith(`${t.prefix}-`))) {
      setBadge(`${tpl.prefix}-${Math.floor(1000 + Math.random() * 9000)}`);
    }
  };

  useEffect(() => {
    applyTemplate(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const togglePerm = (key: string) =>
    setPerms((prev) => (prev.includes(key) ? prev.filter((p) => p !== key) : [...prev, key]));

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    const cleanBadge = badge.trim().toUpperCase();
    if (!/^[A-Z0-9-]{3,32}$/.test(cleanBadge)) return setError("Badge ID must be 3–32 characters (letters, digits, dashes).");
    if (name.trim().length < 2) return setError("Enter the officer's full name.");
    if (role.trim().length < 2) return setError("Enter a role title.");
    if (!/^\d{4,12}$/.test(pin.trim())) return setError("Security PIN must be 4–12 digits.");
    if (perms.length === 0) return setError("Select at least one permission.");

    setBusy(true);
    try {
      await forensicApi.createOfficer({
        badge: cleanBadge,
        name: name.trim(),
        role: role.trim(),
        clearance: clearance.trim().toUpperCase() || "LEVEL-2 FIELD",
        pin: pin.trim(),
        permissions: perms,
      });
      setNotice(`Officer ${cleanBadge} (${role.trim()}) registered. They can now sign in with badge ${cleanBadge} and their PIN.`);
      setName("");
      setPin("");
      setBadge(`${ROLE_TEMPLATES[templateIdx].prefix}-${Math.floor(1000 + Math.random() * 9000)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register officer.");
    } finally {
      setBusy(false);
    }
  };

  const handleRemove = async (off: OfficerProfile) => {
    if (!window.confirm(`Remove ${off.name} (${off.badge}) from the officer roster?`)) return;
    setError(null);
    setNotice(null);
    try {
      await forensicApi.deleteOfficer(off.badge);
      setNotice(`Officer ${off.badge} removed.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove officer.");
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-5xl max-h-[92vh] overflow-y-auto rounded-2xl bg-slate-900 border border-cyan-500/30 shadow-[0_0_40px_rgba(34,211,238,0.15)]">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <Users className="w-5 h-5 text-cyan-400" />
            <div>
              <h2 className="text-sm font-bold text-white">Investigating Officer Roles &amp; Access</h2>
              <p className="text-[11px] text-slate-400">
                Register officers, assign roles, clearance levels and permissions for this command center.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close officer management"
            className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {(error || notice) && (
          <div
            className={`mx-5 mt-4 px-3 py-2 rounded-xl text-xs flex items-start gap-2 ${
              error
                ? "bg-rose-500/10 border border-rose-500/30 text-rose-300"
                : "bg-emerald-500/10 border border-emerald-500/30 text-emerald-300"
            }`}
          >
            {error ? <AlertTriangle className="w-4 h-4 shrink-0" /> : <ShieldCheck className="w-4 h-4 shrink-0" />}
            <span>{error || notice}</span>
          </div>
        )}

        <div className="grid lg:grid-cols-2 gap-5 p-5">
          {/* Add officer form */}
          <form onSubmit={handleAdd} className="space-y-3 bg-slate-950/60 border border-slate-800 rounded-xl p-4">
            <div className="flex items-center gap-2 text-xs font-bold text-cyan-300 uppercase tracking-wider">
              <UserPlus className="w-4 h-4" /> Add Investigating Officer
            </div>

            <label className="block text-[11px] text-slate-400">
              Role template
              <select
                value={templateIdx}
                onChange={(e) => applyTemplate(Number(e.target.value))}
                className="mt-1 w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2 text-xs text-slate-100"
              >
                {ROLE_TEMPLATES.map((tpl, i) => (
                  <option key={tpl.role} value={i}>
                    {tpl.role}
                  </option>
                ))}
              </select>
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label className="block text-[11px] text-slate-400">
                Badge ID
                <input
                  value={badge}
                  onChange={(e) => setBadge(e.target.value.toUpperCase())}
                  placeholder="IO-5531"
                  className="mt-1 w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2 text-xs font-mono text-slate-100"
                />
              </label>
              <label className="block text-[11px] text-slate-400">
                Security PIN
                <input
                  type="password"
                  inputMode="numeric"
                  value={pin}
                  onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
                  placeholder="4–12 digits"
                  className="mt-1 w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2 text-xs font-mono text-slate-100"
                />
              </label>
            </div>

            <label className="block text-[11px] text-slate-400">
              Full name &amp; rank
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="SI. Priya Nair"
                className="mt-1 w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2 text-xs text-slate-100"
              />
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label className="block text-[11px] text-slate-400">
                Role title
                <input
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  className="mt-1 w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2 text-xs text-slate-100"
                />
              </label>
              <label className="block text-[11px] text-slate-400">
                Clearance level
                <input
                  value={clearance}
                  onChange={(e) => setClearance(e.target.value)}
                  className="mt-1 w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2 text-xs font-mono text-slate-100"
                />
              </label>
            </div>

            <div>
              <div className="text-[11px] text-slate-400 mb-1.5">Permissions</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                {ALL_PERMISSIONS.map((p) => (
                  <label
                    key={p.key}
                    className={`flex items-center gap-2 px-2.5 py-1.5 rounded-lg border text-[11px] cursor-pointer ${
                      perms.includes(p.key)
                        ? "bg-cyan-500/10 border-cyan-500/40 text-cyan-200"
                        : "bg-slate-900 border-slate-800 text-slate-400"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={perms.includes(p.key)}
                      onChange={() => togglePerm(p.key)}
                      className="accent-cyan-400"
                    />
                    {p.label}
                  </label>
                ))}
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl text-xs font-bold bg-gradient-to-r from-cyan-400 to-emerald-400 text-slate-950 disabled:opacity-50"
            >
              <UserPlus className="w-4 h-4" />
              {busy ? "Registering..." : "Register Officer"}
            </button>
          </form>

          {/* Roster */}
          <div className="space-y-2">
            <div className="text-xs font-bold text-cyan-300 uppercase tracking-wider">
              Active Roster ({roster.length})
            </div>
            {roster.map((off) => {
              const builtin = BUILTIN_OFFICER_BADGES.has(off.badge);
              const isSelf = off.badge === activeOfficer.badge;
              return (
                <div key={off.badge} className="bg-slate-950/60 border border-slate-800 rounded-xl p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-slate-100 truncate">
                        {off.name} {isSelf && <span className="text-emerald-400">(you)</span>}
                      </div>
                      <div className="text-[11px] text-slate-400 truncate">{off.role}</div>
                      <div className="text-[10px] font-mono text-cyan-400 mt-0.5">
                        {off.badge} • {off.clearance}
                      </div>
                    </div>
                    {builtin || isSelf ? (
                      <span className="flex items-center gap-1 text-[10px] text-slate-500 shrink-0">
                        <Lock className="w-3 h-3" /> {builtin ? "Built-in" : "Signed in"}
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleRemove(off)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-300 hover:bg-rose-500/10 shrink-0"
                        aria-label={`Remove ${off.badge}`}
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1 mt-2">
                    {off.permissions.map((p) => (
                      <span
                        key={p}
                        className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700"
                      >
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};

