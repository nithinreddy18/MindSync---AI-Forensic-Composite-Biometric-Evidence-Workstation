import React, { useState, useRef, useEffect } from "react";
import {
  MessageSquare,
  Send,
  Crosshair,
  Bot,
  User,
  Sparkles,
  UserCheck,
  Mic,
  Square,
  Volume2,
  HelpCircle,
} from "lucide-react";
import { CaseDetail, forensicApi } from "../api";
import {
  LanguageCode,
  SUPPORTED_LANGUAGES,
  TRANSLATIONS,
} from "../i18n";

interface InterviewPanelProps {
  activeCase: CaseDetail | null;
  isProcessing: boolean;
  canEdit: boolean;
  language: LanguageCode;
  onSendStatement: (message: string, forcedRegion: string | null) => void;
}

const QUICK_WITNESS_PROMPTS = [
  {
    label: "Wider Nose + Rounder Jaw",
    region: null,
    text: "His nose was actually wider and flatter at the bridge, and his jawline was much rounder and heavier.",
  },
  {
    label: "Narrow Squinting Eyes",
    region: "eyes",
    text: "His eyes were narrower and squinting with thick furrowed eyebrows.",
  },
  {
    label: "Full Beard + Thin Lips",
    region: "mouth",
    text: "His mouth had thinner downturned lips and a heavier dark beard around the chin.",
  },
];

const ATTRIBUTE_META: Record<string, { title: string; badge: string }> = {
  age: { title: "Estimated Age", badge: "DEMOGRAPHIC" },
  gender: { title: "Gender Identity", badge: "DEMOGRAPHIC" },
  ethnicity: { title: "Complexion / Heritage", badge: "DEMOGRAPHIC" },
  face_shape_and_jawline: { title: "Craniofacial & Jawline Contour", badge: "JAWLINE (40PX)" },
  eyes: { title: "Ocular & Eyebrow Anatomy", badge: "EYES (25PX)" },
  nose: { title: "Nasal Bridge & Nostrils", badge: "NOSE (25PX)" },
  mouth_and_lips: { title: "Oral Commissure & Lips", badge: "MOUTH (25PX)" },
  hair_and_facial_hair: { title: "Cranial Hair & Beard / Stubble", badge: "HAIR ZONE" },
  distinguishing_marks: { title: "Scars / Tattoos / Marks", badge: "FORENSIC MARK" },
};

export const InterviewPanel: React.FC<InterviewPanelProps> = ({
  activeCase,
  isProcessing,
  canEdit,
  language,
  onSendStatement,
}) => {
  const t = TRANSLATIONS[language];
  const [input, setInput] = useState("");
  const [selectedRegion, setSelectedRegion] = useState<string | null>(null);
  const [showProfileView, setShowProfileView] = useState(false);

  // Speech-to-Text state
  const [isListening, setIsListening] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState<string | null>(null);
  const recognitionRef = useRef<any>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeCase?.chat_history]);

  const targetChips = [
    { id: null, label: t.autoClassify, hint: "AI automatically detects which feature changed" },
    { id: "jawline", label: t.jawlineRegion, hint: "Locks everything except chin & jaw (40px mask)" },
    { id: "eyes", label: t.eyesRegion, hint: "Locks everything except eyes & brows (25px mask)" },
    { id: "nose", label: t.noseRegion, hint: "Locks everything except nasal bridge & nostrils" },
    { id: "mouth", label: t.mouthRegion, hint: "Locks everything except mouth & lips" },
    { id: "hair", label: t.hairRegion, hint: "Updates hairstyle or facial hair" },
    { id: "full_face", label: t.fullFaceRegion, hint: "Re-synthesizes the entire portrait" },
  ];

  const speakTextAloud = (text: string) => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const langObj = SUPPORTED_LANGUAGES.find((l) => l.code === language);
    if (langObj) utterance.lang = langObj.speechLocale;
    window.speechSynthesis.speak(utterance);
  };

  const toggleVoiceRecording = async () => {
    if (isListening) {
      setIsListening(false);
      setVoiceStatus(null);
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
        recognition.interimResults = true;

        recognition.onstart = () => {
          setIsListening(true);
          setVoiceStatus(`Listening in ${langObj.nativeLabel} (${langObj.label})... Speak clearly`);
        };

        recognition.onresult = (event: any) => {
          let finalTranscript = "";
          let interimTranscript = "";
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const piece = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              finalTranscript += piece + " ";
            } else {
              interimTranscript += piece;
            }
          }
          if (finalTranscript.trim()) {
            setInput((prev) => (prev ? `${prev.trim()} ${finalTranscript.trim()}` : finalTranscript.trim()));
          }
          if (interimTranscript) {
            setVoiceStatus(`Hearing: "${interimTranscript}"`);
          }
        };

        recognition.onerror = () => {
          setIsListening(false);
          setVoiceStatus(null);
        };

        recognition.onend = () => {
          setIsListening(false);
          setVoiceStatus(null);
        };

        recognitionRef.current = recognition;
        recognition.start();
        return;
      } catch {}
    }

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
          setVoiceStatus("Transcribing voice with Groq Whisper AI...");
          try {
            const res = await forensicApi.transcribeSpeechAudio(blob, language);
            if (res.text) {
              setInput((prev) => (prev ? `${prev.trim()} ${res.text}` : res.text));
            }
          } catch (err) {
            console.error("Whisper transcription error:", err);
          } finally {
            setVoiceStatus(null);
          }
        }
      };

      mediaRecorderRef.current = recorder;
      setIsListening(true);
      setVoiceStatus(`Recording audio (${langObj.nativeLabel})... Click Stop when done`);
      recorder.start();
    } catch (err) {
      setVoiceStatus("Microphone permission denied in browser.");
      setTimeout(() => setVoiceStatus(null), 3000);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isProcessing || !activeCase || !canEdit) return;
    if (isListening) {
      toggleVoiceRecording();
    }
    onSendStatement(input.trim(), selectedRegion);
    setInput("");
  };

  return (
    <section className="glass-panel rounded-2xl flex flex-col h-[780px] overflow-hidden">
      {/* Step 1 Header Banner */}
      <div className="px-4 py-3.5 border-b border-slate-800/90 bg-slate-950/75 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-cyan-500/15 border border-cyan-400/40 flex items-center justify-center text-cyan-400 font-mono text-xs font-extrabold">
            01
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <h2 className="text-xs sm:text-sm font-bold text-white">
                {t.interviewTitle}
              </h2>
            </div>
            <p className="text-[11px] text-slate-400">
              {t.interviewSubtitle}
            </p>
          </div>
        </div>

        {/* Segmented Tab Switcher: Chat vs Suspect Anatomy Profile */}
        <div className="inline-flex rounded-xl p-0.5 bg-slate-900 border border-slate-800 shrink-0">
          <button
            type="button"
            onClick={() => setShowProfileView(false)}
            className={`flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold transition ${
              !showProfileView
                ? "bg-cyan-400 text-slate-950 shadow"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <MessageSquare className="w-3 h-3" />
            <span>{t.viewChat}</span>
          </button>
          <button
            type="button"
            onClick={() => setShowProfileView(true)}
            className={`flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold transition ${
              showProfileView
                ? "bg-emerald-400 text-slate-950 shadow"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <UserCheck className="w-3 h-3" />
            <span>{t.viewAttributes}</span>
          </button>
        </div>
      </div>

      {/* Self-Explanatory Target Feature Lock Bar */}
      <div className="px-4 py-2.5 bg-slate-950/55 border-b border-slate-800/80">
        <div className="flex items-center justify-between text-[11px] text-slate-400 mb-1.5">
          <span className="flex items-center gap-1.5 font-medium text-slate-300">
            <Crosshair className="w-3.5 h-3.5 text-emerald-400" />
            {t.targetRegionLock}
          </span>
          <span className="text-[10px] text-slate-500 flex items-center gap-1">
            <HelpCircle className="w-3 h-3" />
            Unselected areas stay 100% untouched
          </span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {targetChips.map((chip) => {
            const active = selectedRegion === chip.id;
            return (
              <button
                key={String(chip.id)}
                type="button"
                title={chip.hint}
                onClick={() => setSelectedRegion(chip.id)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition border ${
                  active
                    ? "bg-emerald-500/20 text-emerald-300 border-emerald-400 shadow-[0_0_12px_rgba(52,211,153,0.25)]"
                    : "bg-slate-900/90 text-slate-400 border-slate-800 hover:text-slate-200 hover:border-slate-700"
                }`}
              >
                {chip.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Content Area: Either Clean Interpretability Suspect Profile Cards or Chat Transcript */}
      {showProfileView && activeCase ? (
        <div className="flex-1 overflow-y-auto p-4 bg-slate-950/50 space-y-2.5">
          <div className="p-3 rounded-xl bg-cyan-500/10 border border-cyan-500/25 flex items-center justify-between">
            <div>
              <div className="text-xs font-bold text-cyan-300">
                Live AI-Extracted Suspect Anatomy Profile
              </div>
              <div className="text-[11px] text-slate-400">
                Automatically updated from witness voice & text statements
              </div>
            </div>
            <span className="font-mono text-xs font-bold text-emerald-400 bg-slate-950 px-2.5 py-1 rounded-lg border border-emerald-500/30">
              Seed #{activeCase.seed}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-2">
            {Object.entries(activeCase.attributes).map(([key, value]) => {
              const meta = ATTRIBUTE_META[key] || {
                title: key.replace(/_/g, " "),
                badge: "ATTRIBUTE",
              };
              return (
                <div
                  key={key}
                  className="p-3 rounded-xl bg-slate-900/90 border border-slate-800/90 hover:border-cyan-500/30 transition flex flex-col gap-1"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-cyan-400">
                      {meta.title}
                    </span>
                    <span className="text-[9px] font-mono px-2 py-0.5 rounded bg-slate-950 text-slate-400 border border-slate-800">
                      {meta.badge}
                    </span>
                  </div>
                  <span className="text-xs text-slate-100 leading-relaxed font-medium">
                    {value}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto p-4 space-y-3.5">
          {activeCase?.chat_history.map((turn, idx) => {
            const isWitness = turn.role === "witness";
            return (
              <div
                key={idx}
                className={`flex flex-col ${isWitness ? "items-end" : "items-start"}`}
              >
                <div className="flex items-center gap-1.5 mb-1 px-1">
                  {isWitness ? (
                    <>
                      <span className="text-[11px] font-bold text-emerald-400">
                        {activeCase.witness_name}
                      </span>
                      <User className="w-3.5 h-3.5 text-emerald-400" />
                    </>
                  ) : (
                    <>
                      <Bot className="w-3.5 h-3.5 text-cyan-400" />
                      <span className="text-[11px] font-bold text-cyan-400">
                        Forensic AI Artist
                      </span>
                      <button
                        type="button"
                        onClick={() => speakTextAloud(turn.content)}
                        title="Listen to AI response aloud"
                        className="inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-300 hover:text-cyan-300 hover:border-cyan-500/40 ml-1 transition"
                      >
                        <Volume2 className="w-3 h-3" />
                        <span>Listen</span>
                      </button>
                    </>
                  )}
                </div>

                <div
                  className={`max-w-[92%] rounded-2xl px-4 py-3 text-xs leading-relaxed border ${
                    isWitness
                      ? "bg-gradient-to-br from-emerald-500/15 to-teal-500/10 border-emerald-500/35 text-slate-100"
                      : "bg-slate-950/90 border-slate-800/90 text-slate-200"
                  }`}
                >
                  <p>{turn.content}</p>
                  {turn.target_regions && turn.target_regions.length > 0 && (
                    <div className="mt-2 pt-2 border-t border-slate-800/80 flex flex-wrap items-center gap-1.5">
                      <span className="text-[10px] text-slate-400">
                        Targeted Facial Region:
                      </span>
                      {turn.target_regions.map((r) => (
                        <span
                          key={r}
                          className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-md bg-cyan-500/15 text-cyan-300 border border-cyan-500/30"
                        >
                          ✓ {r.replace("_", " ")}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {isProcessing && (
            <div className="flex items-center gap-3 text-xs text-cyan-300 bg-cyan-500/10 border border-cyan-400/40 rounded-2xl px-4 py-3 shadow-lg">
              <Sparkles className="w-4 h-4 animate-spin shrink-0 text-cyan-400" />
              <div>
                <div className="font-bold">Updating Suspect Profile & Sketch...</div>
                <div className="text-[11px] text-slate-300">
                  Extracting 468 MediaPipe landmarks & inpainting isolated region
                </div>
              </div>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>
      )}

      {/* Quick 1-Click Witness Statements */}
      {canEdit && (
        <div className="px-4 py-2.5 bg-slate-950/75 border-t border-slate-800/80">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
            {t.quickWitnessPrompts}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {QUICK_WITNESS_PROMPTS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                disabled={isProcessing}
                onClick={() => {
                  setSelectedRegion(preset.region);
                  onSendStatement(preset.text, preset.region);
                }}
                className="text-[11px] font-medium px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-cyan-500/15 text-cyan-300 border border-slate-800 hover:border-cyan-500/40 transition disabled:opacity-40"
              >
                + {preset.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Animated Soundbar Voice Dictation Banner */}
      {voiceStatus && (
        <div className="px-4 py-2 bg-rose-500/15 border-t border-rose-500/40 flex items-center justify-between text-xs text-rose-200">
          <div className="flex items-center gap-2.5 font-semibold truncate">
            <div className="flex items-end gap-0.5 h-3.5">
              <span className="w-1 h-full bg-rose-400 rounded-full soundbar-1" />
              <span className="w-1 h-full bg-rose-400 rounded-full soundbar-2" />
              <span className="w-1 h-full bg-rose-400 rounded-full soundbar-3" />
              <span className="w-1 h-full bg-rose-400 rounded-full soundbar-4" />
            </div>
            <span className="truncate">{voiceStatus}</span>
          </div>
          <button
            type="button"
            onClick={toggleVoiceRecording}
            className="text-[11px] font-bold text-rose-300 hover:text-white underline ml-2 shrink-0"
          >
            Finish Dictation
          </button>
        </div>
      )}

      {/* Witness Statement Input Form with Voice Microphone */}
      <form
        onSubmit={handleSubmit}
        className="p-3 bg-slate-950 border-t border-slate-800 flex items-center gap-2"
      >
        <button
          type="button"
          disabled={!activeCase || isProcessing || !canEdit}
          onClick={toggleVoiceRecording}
          title={isListening ? t.listeningSpeakNow : t.speakDescription}
          className={`px-3.5 py-2.5 rounded-xl font-bold text-xs flex items-center gap-1.5 border transition shrink-0 disabled:opacity-40 ${
            isListening
              ? "bg-rose-500 text-white border-rose-400 shadow-[0_0_20px_rgba(244,63,94,0.5)]"
              : "bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 border-cyan-500/40"
          }`}
        >
          {isListening ? (
            <>
              <Square className="w-3.5 h-3.5 fill-current" />
              <span>Stop</span>
            </>
          ) : (
            <>
              <Mic className="w-4 h-4" />
              <span className="hidden sm:inline">{t.speakDescription}</span>
            </>
          )}
        </button>

        <input
          type="text"
          disabled={!activeCase || isProcessing || !canEdit}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={canEdit ? t.inputPlaceholder : t.readOnlyAuditorNotice}
          className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-400"
        />

        <button
          type="submit"
          disabled={!activeCase || isProcessing || !input.trim() || !canEdit}
          className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-cyan-400 to-emerald-400 hover:from-cyan-300 hover:to-emerald-300 text-slate-950 text-xs font-extrabold flex items-center gap-1.5 disabled:opacity-40 transition shrink-0 shadow-[0_0_15px_rgba(34,211,238,0.25)]"
        >
          <Send className="w-3.5 h-3.5" />
          <span>{t.synthesizeBtn}</span>
        </button>
      </form>
    </section>
  );
};
