import React, { useState, useRef } from "react";
import {
  ShieldCheck,
  Cpu,
  UserCheck,
  FolderPlus,
  FolderOpen,
  Download,
  Lock,
  Sparkles,
  Globe,
  LogOut,
  Mic,
  Square,
  Users,
} from "lucide-react";
import { OfficerManagementPanel, useOfficerRoster } from "./OfficerManagementPanel";
import {
  CaseDetail,
  HealthStatus,
  OfficerProfile,
  forensicApi,
} from "../api";
import {
  LanguageCode,
  SUPPORTED_LANGUAGES,
  TRANSLATIONS,
} from "../i18n";

interface TopNavBarProps {
  cases: CaseDetail[];
  activeCase: CaseDetail | null;
  activeOfficer: OfficerProfile;
  health: HealthStatus | null;
  isExporting: boolean;
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  onSelectCase: (caseId: string) => void;
  onSelectOfficer: (officer: OfficerProfile) => void;
  onCreateCase: (title: string, witnessName: string, initialDesc: string) => void;
  onExportHighRes: () => void;
  onLogout: () => void;
}

export const TopNavBar: React.FC<TopNavBarProps> = ({
  cases,
  activeCase,
  activeOfficer,
  health,
  isExporting,
  language,
  onChangeLanguage,
  onSelectCase,
  onSelectOfficer,
  onCreateCase,
  onExportHighRes,
  onLogout,
}) => {
  const t = TRANSLATIONS[language];
  const canCreateCase = activeOfficer.permissions.includes("create_case");
  const canManageOfficers = activeOfficer.permissions.includes("manage_officers");
  const roster = useOfficerRoster();
  const [showOfficerPanel, setShowOfficerPanel] = useState(false);

  const [showNewCaseModal, setShowNewCaseModal] = useState(false);
  const [title, setTitle] = useState("Case #2026-9042: Bank Vault Witness Composite");
  const [witnessName, setWitnessName] = useState("Eyewitness R. Sharma");
  const [initialDesc, setInitialDesc] = useState(
    "Male in his early 40s, gaunt face with a sharp square jawline, deep-set dark eyes with thick furrowed brows, crooked hooked nose, thin lips, receding dark hair with heavy stubble, vertical scar on right cheek."
  );

  // Voice recording inside New Case Modal
  const [isRecordingModal, setIsRecordingModal] = useState(false);
  const recognitionRef = useRef<any>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const toggleModalVoiceInput = async () => {
    if (isRecordingModal) {
      setIsRecordingModal(false);
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {}
      }
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
      return;
    }

    const langObj = SUPPORTED_LANGUAGES.find((l) => l.code === language) || SUPPORTED_LANGUAGES[0];
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (SpeechRec) {
      try {
        const recognition = new SpeechRec();
        recognition.lang = langObj.speechLocale;
        recognition.continuous = true;
        recognition.interimResults = false;
        recognition.onresult = (event: any) => {
          let transcript = "";
          for (let i = event.resultIndex; i < event.results.length; i++) {
            if (event.results[i].isFinal) {
              transcript += event.results[i][0].transcript + " ";
            }
          }
          if (transcript.trim()) {
            setInitialDesc((prev) => (prev ? `${prev.trim()} ${transcript.trim()}` : transcript.trim()));
          }
        };
        recognition.onerror = () => setIsRecordingModal(false);
        recognition.onend = () => setIsRecordingModal(false);
        recognitionRef.current = recognition;
        setIsRecordingModal(true);
        recognition.start();
        return;
      } catch {}
    }

    // Fallback: MediaRecorder -> Groq Whisper API
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        if (blob.size > 0) {
          try {
            const res = await forensicApi.transcribeSpeechAudio(blob, language);
            if (res.text) {
              setInitialDesc((prev) => (prev ? `${prev.trim()} ${res.text}` : res.text));
            }
          } catch (err) {
            console.error("Whisper transcription error:", err);
          }
        }
      };
      mediaRecorderRef.current = recorder;
      setIsRecordingModal(true);
      recorder.start();
    } catch (err) {
      console.error("Microphone permission denied:", err);
    }
  };

  const handleCreateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    onCreateCase(title.trim(), witnessName.trim() || "Anonymous Witness", initialDesc.trim());
    setShowNewCaseModal(false);
  };

  return (
    <>
      <header className="border-b border-slate-800/90 bg-slate-950/95 backdrop-blur-md px-5 py-3 flex flex-wrap items-center justify-between gap-3 sticky top-0 z-30">
        {/* Left: Brand & Hardware Status */}
        <div className="flex items-center gap-3.5">
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-cyan-500/10 border border-cyan-400/40 flex items-center justify-center shadow-[0_0_15px_rgba(34,211,238,0.2)]">
              <ShieldCheck className="w-6 h-6 text-cyan-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs uppercase tracking-widest text-cyan-400 font-bold">
                  MINDSYNC // T1-22
                </span>
                <span className="text-[10px] font-mono bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 px-2 py-0.5 rounded-full">
                  AI ENGINE READY
                </span>
              </div>
              <h1 className="text-xs sm:text-sm font-bold tracking-tight text-slate-100">
                {t.appSubtitle}
              </h1>
            </div>
          </div>

          <div className="hidden 2xl:flex items-center gap-2 pl-3 border-l border-slate-800 text-xs font-mono">
            <Cpu className="w-4 h-4 text-emerald-400" />
            <div className="flex flex-col">
              <span className="text-slate-300 font-semibold">
                RealVisXL V4.0 Lightning
              </span>
              <span className="text-[10px] text-slate-500">
                Zero-Copy Shared Inpaint • Tile={health?.esrgan_tile_size || 512}
              </span>
            </div>
          </div>
        </div>

        {/* Center: Case File Selector + New Case + Seed */}
        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex items-center bg-slate-900 border border-slate-800 rounded-xl px-3 py-1.5 gap-2">
            <FolderOpen className="w-4 h-4 text-cyan-400 shrink-0" />
            <div className="flex flex-col">
              <span className="text-[9px] font-mono uppercase tracking-wider text-slate-400">
                {t.activeCaseDossier}
              </span>
              <select
                aria-label="Select Active Case File"
                value={activeCase?.id || ""}
                onChange={(e) => onSelectCase(e.target.value)}
                className="bg-transparent text-xs font-mono text-slate-100 focus:outline-none cursor-pointer pr-2"
              >
                {cases.map((c) => (
                  <option key={c.id} value={c.id} className="bg-slate-900 text-slate-100">
                    {c.id} — {c.title.replace(/^Case #[A-Z0-9-]+:\s*/i, "")}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {canCreateCase && (
            <button
              type="button"
              onClick={() => setShowNewCaseModal(true)}
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-900 hover:bg-slate-800 text-cyan-300 border border-cyan-500/30 transition"
            >
              <FolderPlus className="w-4 h-4" />
              <span>{t.newCase}</span>
            </button>
          )}

          {activeCase && (
            <div className="hidden lg:flex items-center gap-1.5 px-2.5 py-2 rounded-xl bg-slate-900/90 border border-slate-800 text-xs font-mono text-slate-300">
              <Lock className="w-3.5 h-3.5 text-emerald-400" />
              <span className="text-emerald-400 font-bold">#{activeCase.seed}</span>
            </div>
          )}
        </div>

        {/* Right: Multilingual Selector + Officer Role Switcher + 4K Export + Logout */}
        <div className="flex items-center gap-2.5 flex-wrap">
          {/* Language Switcher */}
          <div className="flex items-center bg-slate-900 border border-slate-800 rounded-xl px-2.5 py-1.5 gap-1.5">
            <Globe className="w-4 h-4 text-cyan-400 shrink-0" />
            <select
              aria-label="Select Language"
              value={language}
              onChange={(e) => onChangeLanguage(e.target.value as LanguageCode)}
              className="bg-transparent text-xs font-semibold text-slate-100 focus:outline-none cursor-pointer"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code} className="bg-slate-900 text-slate-100">
                  {l.nativeLabel}
                </option>
              ))}
            </select>
          </div>

          {/* Active Officer Badge Switcher */}
          <div className="flex items-center bg-slate-900/90 border border-cyan-500/30 rounded-xl px-2.5 py-1.5 gap-2">
            <UserCheck className="w-4 h-4 text-cyan-400 shrink-0" />
            <div className="flex flex-col">
              <span className="text-[9px] font-mono uppercase tracking-wider text-cyan-400">
                {activeOfficer.clearance}
              </span>
              <select
                aria-label="Switch Active Officer Badge"
                value={activeOfficer.badge}
                onChange={(e) => {
                  const found = roster.find((o) => o.badge === e.target.value);
                  if (found) onSelectOfficer(found);
                }}
                className="bg-transparent text-xs font-mono text-slate-100 focus:outline-none cursor-pointer"
              >
                {roster.map((off) => (
                  <option key={off.badge} value={off.badge} className="bg-slate-900 text-slate-100">
                    [{off.badge}] {off.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {canManageOfficers && (
            <button
              type="button"
              onClick={() => setShowOfficerPanel(true)}
              title="Manage investigating officer roles"
              className="flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-semibold bg-slate-900 hover:bg-slate-800 text-cyan-300 border border-cyan-500/30 transition"
            >
              <Users className="w-4 h-4" />
              <span>Officers</span>
            </button>
          )}

          <button
            type="button"
            disabled={!activeCase || isExporting}
            onClick={onExportHighRes}
            className="flex items-center gap-2 px-3.5 py-2.5 rounded-xl text-xs font-bold bg-gradient-to-r from-cyan-400 to-emerald-400 hover:from-cyan-300 hover:to-emerald-300 text-slate-950 shadow-[0_0_20px_rgba(34,211,238,0.25)] disabled:opacity-50 transition"
          >
            {isExporting ? (
              <>
                <Sparkles className="w-4 h-4 animate-spin" />
                <span>{t.upscaling4K}</span>
              </>
            ) : (
              <>
                <Download className="w-4 h-4" />
                <span>{t.export4KDossier}</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={onLogout}
            title={t.logoutBtn}
            className="flex items-center gap-1 px-2.5 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-rose-300 border border-slate-800 text-xs transition"
          >
            <LogOut className="w-4 h-4" />
            <span className="hidden sm:inline">{t.logoutBtn}</span>
          </button>
        </div>
      </header>

      {/* New Case Modal with Speech-to-Text */}
      {showNewCaseModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-cyan-500/40 rounded-2xl max-w-lg w-full p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-slate-800">
              <h2 className="text-base font-bold text-cyan-400 flex items-center gap-2">
                <FolderPlus className="w-5 h-5" />
                {t.newCase}
              </h2>
              <button
                type="button"
                onClick={() => setShowNewCaseModal(false)}
                className="text-slate-400 hover:text-slate-200 text-xs font-mono"
              >
                [ESC]
              </button>
            </div>

            <form onSubmit={handleCreateSubmit} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Case Title / Incident Reference
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Eyewitness Name / Identifier
                </label>
                <input
                  type="text"
                  required
                  value={witnessName}
                  onChange={(e) => setWitnessName(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="block text-xs font-semibold text-slate-300">
                    Initial Witness Description (Speak or Type)
                  </label>
                  <button
                    type="button"
                    onClick={toggleModalVoiceInput}
                    className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold border transition ${
                      isRecordingModal
                        ? "bg-rose-500/20 text-rose-300 border-rose-500 animate-pulse"
                        : "bg-cyan-500/15 text-cyan-300 border-cyan-500/40 hover:bg-cyan-500/25"
                    }`}
                  >
                    {isRecordingModal ? (
                      <>
                        <Square className="w-3 h-3 fill-current" />
                        <span>{t.listeningSpeakNow}</span>
                      </>
                    ) : (
                      <>
                        <Mic className="w-3.5 h-3.5" />
                        <span>{t.speakDescription}</span>
                      </>
                    )}
                  </button>
                </div>
                <textarea
                  rows={4}
                  value={initialDesc}
                  onChange={(e) => setInitialDesc(e.target.value)}
                  placeholder={t.inputPlaceholder}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowNewCaseModal(false)}
                  className="px-4 py-2.5 rounded-xl text-xs font-semibold text-slate-300 bg-slate-800 hover:bg-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2.5 rounded-xl text-xs font-bold bg-cyan-400 text-slate-950 hover:bg-cyan-300"
                >
                  Create Case & Generate Sketch
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showOfficerPanel && (
        <OfficerManagementPanel activeOfficer={activeOfficer} onClose={() => setShowOfficerPanel(false)} />
      )}
    </>
  );
};
