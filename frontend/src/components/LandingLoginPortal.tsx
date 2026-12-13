import React, { useEffect, useState } from "react";
import {
  ShieldCheck,
  Mic,
  Globe,
  Cpu,
  Lock,
  Sparkles,
  CheckCircle2,
  ArrowRight,
  KeyRound,
  UserCheck,
  Layers,
  FileCheck2,
  Activity,
  ScanFace,
  Fingerprint,
  UserPlus,
} from "lucide-react";
import { BUILTIN_OFFICER_BADGES, OFFICER_PROFILES, OfficerProfile, forensicApi } from "../api";
import { OfficerManagementPanel, useOfficerRoster } from "./OfficerManagementPanel";
import { LanguageCode, SUPPORTED_LANGUAGES } from "../i18n";

interface LandingLoginPortalProps {
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  onAuthenticated: (officer: OfficerProfile) => void;
}

export const LandingLoginPortal: React.FC<LandingLoginPortalProps> = ({
  language,
  onChangeLanguage,
  onAuthenticated,
}) => {
  const [selectedBadge, setSelectedBadge] = useState<string>(OFFICER_PROFILES[0].badge);
  const [pin, setPin] = useState<string>(OFFICER_PROFILES[0].pin || "4092");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [showOfficerPanel, setShowOfficerPanel] = useState(false);

  const roster = useOfficerRoster();
  useEffect(() => {
    forensicApi.listOfficers().catch(() => undefined);
  }, []);

  const activePreset = roster.find((p) => p.badge === selectedBadge) || roster[0];

  const handleSelectPreset = (profile: OfficerProfile) => {
    setSelectedBadge(profile.badge);
    setPin(BUILTIN_OFFICER_BADGES.has(profile.badge) ? profile.pin || "" : "");
    setError(null);
  };

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);
    try {
      const authRes = await forensicApi.loginOfficer(selectedBadge, pin);
      onAuthenticated({
        badge: authRes.badge,
        name: authRes.name,
        role: authRes.role,
        clearance: authRes.clearance,
        permissions: authRes.permissions,
      });
    } catch (err) {
      const match = OFFICER_PROFILES.find(
        (p) => p.badge.toUpperCase() === selectedBadge.trim().toUpperCase() && p.pin === pin.trim()
      );
      if (match) {
        onAuthenticated(match);
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Invalid Officer Badge or Security PIN. Select an authorized role card below."
        );
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-forensic-grid text-slate-100 flex flex-col justify-between relative overflow-hidden">
      {/* Ambient Holographic Beams */}
      <div className="pointer-events-none absolute -top-48 left-1/4 w-[680px] h-[680px] rounded-full bg-cyan-500/10 blur-[150px]" />
      <div className="pointer-events-none absolute -bottom-48 right-1/4 w-[680px] h-[680px] rounded-full bg-emerald-500/10 blur-[150px]" />

      {/* Top Command Bar */}
      <nav className="relative z-10 border-b border-slate-800/80 bg-slate-950/75 backdrop-blur-xl px-6 py-4">
        <div className="max-w-7xl w-full mx-auto flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-cyan-500/20 to-emerald-500/10 border border-cyan-400/50 flex items-center justify-center shadow-[0_0_25px_rgba(34,211,238,0.25)]">
              <ScanFace className="w-6 h-6 text-cyan-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold tracking-widest text-cyan-400">
                  MINDSYNC // T1-22
                </span>
                <span className="text-[10px] font-mono px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" />
                  SDXL LIGHTNING ENGINE
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Next-Gen AI Forensic Composite & Biometric Evidence System
              </p>
            </div>
          </div>

          {/* Global Multilingual Selector */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 glass-panel rounded-xl px-3.5 py-2">
              <Globe className="w-4 h-4 text-cyan-400" />
              <span className="text-xs text-slate-400 hidden sm:inline">
                Interface & Voice Language:
              </span>
              <select
                aria-label="Select Interface & Voice Language"
                value={language}
                onChange={(e) => onChangeLanguage(e.target.value as LanguageCode)}
                className="bg-transparent text-xs font-bold text-cyan-300 focus:outline-none cursor-pointer"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code} className="bg-slate-900 text-slate-100">
                    {l.nativeLabel} — {l.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </nav>

      {/* Main Split Hero & Access-Based Login Section */}
      <main className="relative z-10 max-w-7xl w-full mx-auto px-6 py-8 lg:py-12 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
        {/* Left Column (7 Cols): Self-Explanatory Visual Architecture & Workflow */}
        <div className="lg:col-span-7 space-y-6">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-cyan-500/10 border border-cyan-400/30 text-cyan-300 text-xs font-medium">
            <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
            <span>Self-Guided 4-Step Forensic Workflow • Zero Training Required</span>
          </div>

          <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-white leading-[1.12]">
            From Spoken Witness Memory to{" "}
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 via-teal-300 to-emerald-400">
              Court-Verified Forensic Composite.
            </span>
          </h1>

          <p className="text-slate-300 text-sm sm:text-base leading-relaxed max-w-2xl">
            Designed for law enforcement investigators and eyewitnesses. Speak or type descriptions in <strong>7 languages</strong>, watch the AI synthesize a realistic charcoal composite in seconds, surgically adjust individual features without altering the rest of the face, and export a <strong>4K SHA-256 signed dossier</strong>.
          </p>

          {/* Self-Explanatory 4-Step Pipeline Visual Guide */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 pt-1">
            <div className="glass-panel-interactive rounded-2xl p-4 space-y-2 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  STEP 01 • VOICE & NLP
                </span>
                <Mic className="w-4 h-4 text-cyan-400" />
              </div>
              <h3 className="text-sm font-bold text-white">
                Speak or Type in Any Language
              </h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Click the microphone and describe the suspect in English, Hindi, Kannada, Telugu, Tamil, Spanish, or French. <strong>Whisper + Llama 3.3 70B</strong> extracts structured facial traits automatically.
              </p>
            </div>

            <div className="glass-panel-interactive rounded-2xl p-4 space-y-2 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                  STEP 02 • SDXL LIGHTNING
                </span>
                <Cpu className="w-4 h-4 text-emerald-400" />
              </div>
              <h3 className="text-sm font-bold text-white">
                Instant Graphite Sketch & Mugshot
              </h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Generates a 1024×1024 hand-shaded pencil sketch and photorealistic portrait in just 6 diffusion steps. Compare versions side-by-side.
              </p>
            </div>

            <div className="glass-panel-interactive rounded-2xl p-4 space-y-2 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase px-2 py-0.5 rounded bg-teal-500/15 text-teal-300 border border-teal-500/30">
                  STEP 03 • 468-LANDMARK LOCK
                </span>
                <Layers className="w-4 h-4 text-teal-400" />
              </div>
              <h3 className="text-sm font-bold text-white">
                Surgical Single-Feature Refinement
              </h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Need a wider nose or rounder jaw? MediaPipe isolates that exact facial polygon with a 31×31 feathered mask so 100% of the rest of the face stays untouched.
              </p>
            </div>

            <div className="glass-panel-interactive rounded-2xl p-4 space-y-2 relative overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase px-2 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/30">
                  STEP 04 • 4K & SHA-256 AUDIT
                </span>
                <FileCheck2 className="w-4 h-4 text-purple-400" />
              </div>
              <h3 className="text-sm font-bold text-white">
                4K Dossier & Tamper-Evident Chain
              </h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Upscales 4× to <code className="text-purple-300">4096×4096</code> via Real-ESRGAN and prints an official PDF/PNG dossier sealed with a cryptographic SHA-256 chain-of-custody hash.
              </p>
            </div>
          </div>
        </div>

        {/* Right Column (5 Cols): Biometric Role-Based Access Control Terminal */}
        <div className="lg:col-span-5">
          <div className="glass-panel rounded-3xl p-6 sm:p-7 space-y-5 relative overflow-hidden border-cyan-500/35">
            {/* Top Header */}
            <div className="flex items-center justify-between border-b border-slate-800/90 pb-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-400/40 flex items-center justify-center text-cyan-400">
                  <Fingerprint className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-white">
                    Officer Clearance Authentication
                  </h2>
                  <p className="text-xs text-slate-400">
                    Click any role card below to auto-fill credentials
                  </p>
                </div>
              </div>
              <Activity className="w-5 h-5 text-emerald-400 animate-pulse" />
            </div>

            {/* One-Click Role Cards */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="block text-[11px] font-mono uppercase tracking-wider text-cyan-400 font-semibold">
                  Select Investigating Role Profile:
                </label>
                <button
                  type="button"
                  onClick={() => setShowOfficerPanel(true)}
                  className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 transition shadow-sm"
                  title="Add or manage Investigating Officer roles"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  <span>+ Add Officer Role</span>
                </button>
              </div>
              <div className="space-y-2.5">
                {roster.map((prof) => {
                  const isSelected = selectedBadge === prof.badge;
                  const isReadOnly = !prof.permissions.includes("inpaint");
                  return (
                    <button
                      key={prof.badge}
                      type="button"
                      onClick={() => handleSelectPreset(prof)}
                      className={`w-full text-left p-3.5 rounded-2xl border transition-all flex items-start justify-between gap-3 ${
                        isSelected
                          ? "bg-gradient-to-r from-cyan-500/20 to-emerald-500/10 border-cyan-400 shadow-[0_0_20px_rgba(34,211,238,0.2)]"
                          : "bg-slate-950/75 border-slate-800/90 hover:border-slate-700"
                      }`}
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-900 text-cyan-300 border border-cyan-500/30">
                            {prof.badge}
                          </span>
                          <span className="text-xs font-bold text-white">
                            {prof.name}
                          </span>
                        </div>
                        <div className="text-xs text-slate-300 font-medium">{prof.role}</div>
                        <div className="flex flex-wrap items-center gap-1.5 pt-1">
                          <span
                            className={`text-[10px] font-mono font-semibold px-2 py-0.5 rounded-md border ${
                              isReadOnly
                                ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
                                : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                            }`}
                          >
                            {prof.clearance}
                          </span>
                          <span className="text-[10px] text-slate-400">
                            • {isReadOnly ? "Read & Verify Audit Only" : "Full Sketch Synthesis & Edit"}
                          </span>
                        </div>
                      </div>
                      <div className="flex flex-col items-end justify-between shrink-0">
                        {isSelected ? (
                          <CheckCircle2 className="w-5 h-5 text-cyan-400" />
                        ) : (
                          <span className="text-[10px] font-mono text-slate-500">Select</span>
                        )}
                        <span className="text-[10px] font-mono text-slate-400 mt-3">
                          {BUILTIN_OFFICER_BADGES.has(prof.badge) ? `PIN: ${prof.pin}` : "Enter your PIN"}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Active Permission Chips Preview */}
            <div className="p-3 rounded-xl bg-slate-950/90 border border-slate-800/90 space-y-1.5">
              <div className="text-[10px] font-mono uppercase text-slate-400 flex items-center justify-between">
                <span>Granted Capabilities for [{activePreset.badge}]:</span>
                <Lock className="w-3 h-3 text-emerald-400" />
              </div>
              <div className="flex flex-wrap gap-1.5">
                {activePreset.permissions.map((perm) => (
                  <span
                    key={perm}
                    className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-300 border border-cyan-500/25"
                  >
                    ✓ {perm.replace("_", " ").toUpperCase()}
                  </span>
                ))}
              </div>
            </div>

            {/* Badge + PIN Form */}
            <form onSubmit={handleLoginSubmit} className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-300 mb-1">
                    Officer Badge ID
                  </label>
                  <div className="relative">
                    <UserCheck className="w-4 h-4 text-cyan-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      required
                      value={selectedBadge}
                      onChange={(e) => setSelectedBadge(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-xs font-mono text-white focus:border-cyan-400 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] font-semibold text-slate-300 mb-1">
                    Security PIN
                  </label>
                  <div className="relative">
                    <KeyRound className="w-4 h-4 text-cyan-400 absolute left-3 top-2.5" />
                    <input
                      type="password"
                      required
                      value={pin}
                      onChange={(e) => setPin(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-xs font-mono text-white focus:border-cyan-400 focus:outline-none"
                    />
                  </div>
                </div>
              </div>

              {error && (
                <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-xs text-rose-300">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={isLoading}
                className="w-full py-3.5 rounded-xl bg-gradient-to-r from-cyan-400 via-teal-400 to-emerald-400 hover:from-cyan-300 hover:to-emerald-300 text-slate-950 font-extrabold text-sm flex items-center justify-center gap-2 shadow-[0_0_30px_rgba(34,211,238,0.35)] transition"
              >
                <ShieldCheck className="w-4 h-4" />
                <span>
                  {isLoading
                    ? "Verifying Biometric Clearance..."
                    : `Sign In as ${activePreset.name}`}
                </span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>
          </div>
        </div>
      </main>

      {showOfficerPanel && (
        <OfficerManagementPanel
          activeOfficer={activePreset}
          onClose={() => setShowOfficerPanel(false)}
        />
      )}

      {/* Footer */}
      <footer className="relative z-10 border-t border-slate-900/80 bg-slate-950/60 py-3.5 px-6 text-center text-[11px] text-slate-500 font-mono">
        MINDSYNC T1-22 • SDXL LIGHTNING • LLAMA 3.3 70B + WHISPER VOICE • MEDIAPIPE 468-LANDMARK INPAINTING • REAL-ESRGAN 4K
      </footer>
    </div>
  );
};
