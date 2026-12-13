import React, { useState, useEffect, useCallback } from "react";
import {
  forensicApi,
  CaseDetail,
  SketchVersion,
  AuditLogEntry,
  AuditVerificationResult,
  ExportDossierResult,
  HealthStatus,
  OFFICER_PROFILES,
  OfficerProfile,
  setActiveOfficerHeader,
  GeometrySliders,
} from "./api";
import { LanguageCode, TRANSLATIONS } from "./i18n";
import { LandingLoginPortal } from "./components/LandingLoginPortal";
import { TopNavBar } from "./components/TopNavBar";
import { InterviewPanel } from "./components/InterviewPanel";
import { CompositeViewport } from "./components/CompositeViewport";
import { FeatureAdjusters } from "./components/FeatureAdjusters";
import { AuditLogPanel } from "./components/AuditLogPanel";
import { FileCheck2, Download, ExternalLink, X, ShieldAlert } from "lucide-react";

export const App: React.FC = () => {
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [language, setLanguage] = useState<LanguageCode>("en");

  const [cases, setCases] = useState<CaseDetail[]>([]);
  const [activeCase, setActiveCase] = useState<CaseDetail | null>(null);
  const [selectedVersion, setSelectedVersion] = useState<SketchVersion | null>(null);
  const [activeOfficer, setActiveOfficer] = useState<OfficerProfile>(OFFICER_PROFILES[0]);
  const [health, setHealth] = useState<HealthStatus | null>(null);

  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [verification, setVerification] = useState<AuditVerificationResult | null>(null);

  const [isProcessing, setIsProcessing] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);

  const [brushEnabled, setBrushEnabled] = useState(false);
  const [customMaskBase64, setCustomMaskBase64] = useState<string | null>(null);
  const [exportModalData, setExportModalData] = useState<ExportDossierResult | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const canEdit = activeOfficer.permissions.includes("inpaint");
  const t = TRANSLATIONS[language];

  const refreshAuditAndVerification = useCallback(async (caseId: string) => {
    try {
      const [logs, verifyRes] = await Promise.all([
        forensicApi.getAuditLogs(caseId),
        forensicApi.verifyAuditChain(caseId),
      ]);
      setAuditLogs(logs);
      setVerification(verifyRes);
    } catch (err) {
      console.error("Failed to refresh audit trail:", err);
    }
  }, []);

  const loadCaseById = useCallback(
    async (caseId: string, logAccess = true) => {
      try {
        setErrorBanner(null);
        const detail = await forensicApi.getCase(caseId, logAccess);
        setActiveCase(detail);
        const latestVer =
          detail.versions.length > 0
            ? detail.versions[detail.versions.length - 1]
            : null;
        setSelectedVersion(latestVer);
        await refreshAuditAndVerification(caseId);
      } catch (err) {
        setErrorBanner(err instanceof Error ? err.message : "Failed to load case file");
      }
    },
    [refreshAuditAndVerification]
  );

  // Boot workspace once officer authenticates
  useEffect(() => {
    if (!isAuthenticated) return;
    const boot = async () => {
      try {
        const [healthRes, casesList] = await Promise.all([
          forensicApi.getHealth(),
          forensicApi.listCases(),
        ]);
        setHealth(healthRes);
        setCases(casesList);
        if (casesList.length > 0) {
          await loadCaseById(casesList[0].id, true);
        }
      } catch (err) {
        setErrorBanner(
          err instanceof Error ? err.message : "Backend API unreachable on port 8000"
        );
      }
    };
    boot();
  }, [isAuthenticated, loadCaseById]);

  const handleAuthenticated = (officer: OfficerProfile) => {
    setActiveOfficer(officer);
    setActiveOfficerHeader(officer);
    setIsAuthenticated(true);
  };

  const handleSelectOfficer = async (officer: OfficerProfile) => {
    setActiveOfficer(officer);
    setActiveOfficerHeader(officer);
    if (!officer.permissions.includes("inpaint")) {
      setBrushEnabled(false);
    }
    if (activeCase) {
      await loadCaseById(activeCase.id, true);
    }
  };

  const handleCreateCase = async (
    title: string,
    witnessName: string,
    initialDesc: string
  ) => {
    try {
      setIsProcessing(true);
      setErrorBanner(null);
      const created = await forensicApi.createCase({
        title,
        witness_name: witnessName,
        initial_description: initialDesc,
      });
      const updatedList = await forensicApi.listCases();
      setCases(updatedList);
      setActiveCase(created);
      setSelectedVersion(
        created.versions.length > 0
          ? created.versions[created.versions.length - 1]
          : null
      );
      await refreshAuditAndVerification(created.id);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to create case");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleSendWitnessStatement = async (
    message: string,
    forcedRegion: string | null
  ) => {
    if (!activeCase) return;
    try {
      setIsProcessing(true);
      setErrorBanner(null);
      const turnRes = await forensicApi.sendWitnessChat(activeCase.id, {
        message,
        forced_target_region: forcedRegion,
        auto_generate: true,
        language,
      });
      setActiveCase(turnRes.case);
      if (turnRes.generated_version) {
        setSelectedVersion(turnRes.generated_version);
      } else if (turnRes.case.versions.length > 0) {
        setSelectedVersion(turnRes.case.versions[turnRes.case.versions.length - 1]);
      }
      await refreshAuditAndVerification(activeCase.id);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Witness statement processing failed");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleToggleMode = async (mode: "sketch" | "photo", loraScale: number) => {
    if (!activeCase) return;
    try {
      const updated = await forensicApi.toggleMode(activeCase.id, mode, loraScale);
      setActiveCase(updated);
      await refreshAuditAndVerification(activeCase.id);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to toggle render mode");
    }
  };

  const handleApplyGeometry = async (sliders: GeometrySliders) => {
    if (!activeCase) return;
    try {
      setIsProcessing(true);
      setErrorBanner(null);
      const updated = await forensicApi.applyGeometrySliders(activeCase.id, {
        ...sliders,
        custom_mask_base64: customMaskBase64,
        refine_with_sdxl: true,
      });
      setActiveCase(updated);
      if (updated.versions.length > 0) {
        setSelectedVersion(updated.versions[updated.versions.length - 1]);
      }
      await refreshAuditAndVerification(activeCase.id);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Geometry slider warp failed");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleDirectRegionInpaint = async (regions: string[]) => {
    if (!activeCase) return;
    try {
      setIsProcessing(true);
      setErrorBanner(null);
      const updated = await forensicApi.generateOrInpaint(activeCase.id, {
        target_regions: regions,
        custom_mask_base64: customMaskBase64,
      });
      setActiveCase(updated);
      if (updated.versions.length > 0) {
        setSelectedVersion(updated.versions[updated.versions.length - 1]);
      }
      await refreshAuditAndVerification(activeCase.id);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Localized region inpainting failed");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleExportHighRes = async () => {
    if (!activeCase) return;
    try {
      setIsExporting(true);
      setErrorBanner(null);
      const res = await forensicApi.exportHighResDossier(activeCase.id);
      setExportModalData(res);
      await refreshAuditAndVerification(activeCase.id);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Real-ESRGAN 4K export failed");
    } finally {
      setIsExporting(false);
    }
  };

  const handleVerifyChain = async () => {
    if (!activeCase) return;
    try {
      setIsVerifying(true);
      const res = await forensicApi.verifyAuditChain(activeCase.id);
      setVerification(res);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Chain verification error");
    } finally {
      setIsVerifying(false);
    }
  };

  if (!isAuthenticated) {
    return (
      <LandingLoginPortal
        language={language}
        onChangeLanguage={setLanguage}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  return (
    <div className="min-h-screen bg-forensic-grid text-slate-100 flex flex-col">
      {/* Top Navigation */}
      <TopNavBar
        cases={cases}
        activeCase={activeCase}
        activeOfficer={activeOfficer}
        health={health}
        isExporting={isExporting}
        language={language}
        onChangeLanguage={setLanguage}
        onSelectCase={(id) => loadCaseById(id, true)}
        onSelectOfficer={handleSelectOfficer}
        onCreateCase={handleCreateCase}
        onExportHighRes={handleExportHighRes}
        onLogout={() => setIsAuthenticated(false)}
      />

      {/* Self-Explanatory 4-Step Workflow Progress Bar */}
      <div className="border-b border-slate-800/80 bg-slate-950/60 backdrop-blur-md px-5 py-2.5">
        <div className="max-w-[1920px] w-full mx-auto grid grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
          <div className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-slate-900/80 border border-cyan-500/25">
            <span className="w-6 h-6 rounded-lg bg-cyan-500/20 text-cyan-300 font-mono text-[11px] font-extrabold flex items-center justify-center shrink-0">
              01
            </span>
            <div className="truncate">
              <div className="font-bold text-slate-100 truncate">Speak or Type Witness Description</div>
              <div className="text-[10px] text-slate-400 truncate">Voice dictation in 7 languages + AI attribute extraction</div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-slate-900/80 border border-emerald-500/25">
            <span className="w-6 h-6 rounded-lg bg-emerald-500/20 text-emerald-300 font-mono text-[11px] font-extrabold flex items-center justify-center shrink-0">
              02
            </span>
            <div className="truncate">
              <div className="font-bold text-slate-100 truncate">Inspect Sketch vs. Photo Viewport</div>
              <div className="text-[10px] text-slate-400 truncate">Toggle Sketch/Photo, Split Compare slider, or 468-Landmark Mask</div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-slate-900/80 border border-teal-500/25">
            <span className="w-6 h-6 rounded-lg bg-teal-500/20 text-teal-300 font-mono text-[11px] font-extrabold flex items-center justify-center shrink-0">
              03
            </span>
            <div className="truncate">
              <div className="font-bold text-slate-100 truncate">Fine-Tune Proportions & Custom Mask</div>
              <div className="text-[10px] text-slate-400 truncate">Adjust jaw/eye/nose/mouth sliders or paint custom region</div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-slate-900/80 border border-purple-500/25">
            <span className="w-6 h-6 rounded-lg bg-purple-500/20 text-purple-300 font-mono text-[11px] font-extrabold flex items-center justify-center shrink-0">
              04
            </span>
            <div className="truncate">
              <div className="font-bold text-slate-100 truncate">Export 4K Dossier & Verify Chain</div>
              <div className="text-[10px] text-slate-400 truncate">Real-ESRGAN 4096px PDF/PNG sealed with SHA-256 hash</div>
            </div>
          </div>
        </div>
      </div>

      {/* Read-Only Auditor Role Banner */}
      {!canEdit && (
        <div className="mx-5 mt-3 px-4 py-2 rounded-xl bg-amber-500/15 border border-amber-500/40 text-xs text-amber-300 flex items-center justify-between">
          <span className="flex items-center gap-2 font-semibold">
            <ShieldAlert className="w-4 h-4 text-amber-400" />
            {t.readOnlyAuditorNotice} ({activeOfficer.badge} — {activeOfficer.name})
          </span>
          <span className="text-[11px] font-mono">
            Switch to DET-4092 or INSP-8814 in the top bar to enable sketch editing
          </span>
        </div>
      )}

      {errorBanner && (
        <div className="mx-5 mt-3 px-4 py-2.5 rounded-xl bg-rose-500/15 border border-rose-500/40 text-xs text-rose-300 flex items-center justify-between">
          <span>{errorBanner}</span>
          <button
            type="button"
            onClick={() => setErrorBanner(null)}
            className="text-rose-200 hover:text-white font-semibold"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 3-Column Forensic Workspace */}
      <main className="flex-1 px-5 py-4 space-y-5 max-w-[1920px] w-full mx-auto">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Left Column (4 cols): Conversational & Voice Witness Interviewer */}
          <div className="lg:col-span-4">
            <InterviewPanel
              activeCase={activeCase}
              isProcessing={isProcessing}
              canEdit={canEdit}
              language={language}
              onSendStatement={handleSendWitnessStatement}
            />
          </div>

          {/* Center Column (5 cols): 1024px Composite Viewport */}
          <div className="lg:col-span-5">
            <CompositeViewport
              activeCase={activeCase}
              selectedVersion={selectedVersion}
              isProcessing={isProcessing}
              brushEnabled={brushEnabled}
              language={language}
              onSelectVersion={(v) => setSelectedVersion(v)}
              onToggleMode={handleToggleMode}
              onMaskBrushChange={(b64) => setCustomMaskBase64(b64)}
            />
          </div>

          {/* Right Column (3 cols): Craniofacial Geometry Sliders + Manual Mask Brush */}
          <div className="lg:col-span-3">
            <FeatureAdjusters
              activeCase={activeCase}
              isProcessing={isProcessing}
              canEdit={canEdit}
              brushEnabled={brushEnabled}
              customMaskBase64={customMaskBase64}
              language={language}
              onToggleBrush={() => setBrushEnabled((v) => !v)}
              onApplyGeometry={handleApplyGeometry}
              onDirectRegionInpaint={handleDirectRegionInpaint}
            />
          </div>
        </div>

        {/* Bottom Dock: Live SHA-256 Chain-of-Custody Audit Log */}
        <AuditLogPanel
          logs={auditLogs}
          verification={verification}
          isVerifying={isVerifying}
          language={language}
          onVerifyChain={handleVerifyChain}
        />
      </main>

      {/* 4K Real-ESRGAN Official Police Composite Dossier Modal */}
      {exportModalData && (
        <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-cyan-400/50 rounded-2xl max-w-2xl w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-800">
              <div className="flex items-center gap-2.5">
                <FileCheck2 className="w-6 h-6 text-emerald-400" />
                <div>
                  <h3 className="text-sm font-bold text-slate-100">
                    4K Real-ESRGAN x4plus Forensic Dossier Ready
                  </h3>
                  <p className="text-xs text-emerald-400">
                    Resolution: {exportModalData.resolution} (Real-ESRGAN Tiled 512px)
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setExportModalData(null)}
                className="text-slate-400 hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="bg-slate-950 border border-slate-800 rounded-xl p-3 max-h-[420px] overflow-y-auto flex justify-center">
              <img
                src={exportModalData.dossier_png_url}
                alt="Official 4K Forensic Composite Dossier"
                className="max-h-[390px] w-auto rounded border border-slate-700"
              />
            </div>

            <div className="p-3 rounded-xl bg-slate-950 border border-cyan-500/30 font-mono text-xs space-y-1">
              <div className="text-[10px] text-cyan-400 uppercase">
                Embedded SHA-256 Chain-of-Custody Verification Hash:
              </div>
              <div className="text-emerald-400 break-all font-bold">
                {exportModalData.chain_of_custody_hash}
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
              <a
                href={exportModalData.upscaled_image_url}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200"
              >
                <ExternalLink className="w-3.5 h-3.5" />
                <span>View Raw 4096×4096 PNG</span>
              </a>

              <a
                href={
                  exportModalData.dossier_png_url.startsWith("data:")
                    ? exportModalData.dossier_png_url
                    : `/api/cases/${encodeURIComponent(exportModalData.case_id)}/export/download?format=png`
                }
                download={`${exportModalData.case_id}_Forensic_Composite_Dossier.png`}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-cyan-400 hover:bg-cyan-300 text-slate-950"
              >
                <Download className="w-4 h-4" />
                <span>Download Dossier PNG</span>
              </a>

              <a
                href={
                  exportModalData.dossier_pdf_url.startsWith("data:")
                    ? exportModalData.dossier_pdf_url
                    : `/api/cases/${encodeURIComponent(exportModalData.case_id)}/export/download?format=pdf`
                }
                download={
                  exportModalData.dossier_pdf_url.startsWith("data:")
                    ? `${exportModalData.case_id}_Forensic_Composite_Dossier.png`
                    : `${exportModalData.case_id}_Forensic_Composite_Dossier.pdf`
                }
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-emerald-400 hover:bg-emerald-300 text-slate-950"
              >
                <Download className="w-4 h-4" />
                <span>Download Official Dossier</span>
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default App;
