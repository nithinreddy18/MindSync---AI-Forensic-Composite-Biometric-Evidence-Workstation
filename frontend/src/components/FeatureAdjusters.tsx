import React, { useState, useEffect } from "react";
import {
  Brush,
  RotateCcw,
  Wand2,
  RefreshCw,
} from "lucide-react";
import { CaseDetail, GeometrySliders } from "../api";
import { LanguageCode, TRANSLATIONS } from "../i18n";

interface FeatureAdjustersProps {
  activeCase: CaseDetail | null;
  isProcessing: boolean;
  canEdit: boolean;
  brushEnabled: boolean;
  customMaskBase64: string | null;
  language: LanguageCode;
  onToggleBrush: () => void;
  onApplyGeometry: (sliders: GeometrySliders) => void;
  onDirectRegionInpaint: (regions: string[]) => void;
}

export const FeatureAdjusters: React.FC<FeatureAdjustersProps> = ({
  activeCase,
  isProcessing,
  canEdit,
  brushEnabled,
  customMaskBase64,
  language,
  onToggleBrush,
  onApplyGeometry,
  onDirectRegionInpaint,
}) => {
  const t = TRANSLATIONS[language];
  const [sliders, setSliders] = useState<GeometrySliders>({
    jaw_width: 0,
    eye_spacing: 0,
    nose_width: 0,
    mouth_width: 0,
  });

  useEffect(() => {
    if (activeCase?.geometry) {
      setSliders({
        jaw_width: activeCase.geometry.jaw_width ?? 0,
        eye_spacing: activeCase.geometry.eye_spacing ?? 0,
        nose_width: activeCase.geometry.nose_width ?? 0,
        mouth_width: activeCase.geometry.mouth_width ?? 0,
      });
    }
  }, [activeCase?.id, activeCase?.geometry]);

  const handleReset = () => {
    setSliders({
      jaw_width: 0,
      eye_spacing: 0,
      nose_width: 0,
      mouth_width: 0,
    });
  };

  return (
    <section className="glass-panel rounded-2xl flex flex-col h-[780px] overflow-hidden">
      {/* Step 3 Header */}
      <div className="px-4 py-3.5 border-b border-slate-800/90 bg-slate-950/75 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-teal-500/15 border border-teal-400/40 flex items-center justify-center text-teal-400 font-mono text-xs font-extrabold">
            03
          </div>
          <div>
            <h2 className="text-xs sm:text-sm font-bold text-white">
              {t.geometryTitle}
            </h2>
            <p className="text-[11px] text-slate-400">
              {t.geometrySubtitle}
            </p>
          </div>
        </div>

        <button
          type="button"
          disabled={!canEdit}
          onClick={handleReset}
          className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs font-medium text-slate-300 hover:text-cyan-300 disabled:opacity-40 transition"
        >
          <RotateCcw className="w-3 h-3" />
          <span>Reset</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Interactive Geometry Sliders */}
        <div className="space-y-3.5 bg-slate-950/70 border border-slate-800/90 rounded-2xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-cyan-400">
              1. Craniofacial Proportion Sliders
            </span>
            <span className="text-[10px] font-mono text-slate-400">
              OpenCV Warp + SDXL
            </span>
          </div>

          {/* Jawline Width */}
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-200 font-semibold">{t.jawWidthLabel}</span>
              <span className="font-mono text-emerald-400 font-bold">
                {sliders.jaw_width > 0 ? `+${sliders.jaw_width.toFixed(2)}` : sliders.jaw_width.toFixed(2)}
              </span>
            </div>
            <input
              type="range"
              disabled={!canEdit}
              min={-0.8}
              max={0.8}
              step={0.05}
              value={sliders.jaw_width}
              onChange={(e) =>
                setSliders((s) => ({ ...s, jaw_width: parseFloat(e.target.value) }))
              }
              className="w-full accent-emerald-400 cursor-pointer disabled:opacity-40"
            />
            <div className="flex justify-between text-[10px] text-slate-500">
              <span>◄ Gaunt / Narrow</span>
              <span>Default</span>
              <span>Broad / Round ►</span>
            </div>
          </div>

          {/* Eye Spacing */}
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-200 font-semibold">{t.eyeSpacingLabel}</span>
              <span className="font-mono text-emerald-400 font-bold">
                {sliders.eye_spacing > 0
                  ? `+${sliders.eye_spacing.toFixed(2)}`
                  : sliders.eye_spacing.toFixed(2)}
              </span>
            </div>
            <input
              type="range"
              disabled={!canEdit}
              min={-0.8}
              max={0.8}
              step={0.05}
              value={sliders.eye_spacing}
              onChange={(e) =>
                setSliders((s) => ({ ...s, eye_spacing: parseFloat(e.target.value) }))
              }
              className="w-full accent-emerald-400 cursor-pointer disabled:opacity-40"
            />
            <div className="flex justify-between text-[10px] text-slate-500">
              <span>◄ Close-Set</span>
              <span>Default</span>
              <span>Wide-Set ►</span>
            </div>
          </div>

          {/* Nose Width */}
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-200 font-semibold">{t.noseWidthLabel}</span>
              <span className="font-mono text-emerald-400 font-bold">
                {sliders.nose_width > 0
                  ? `+${sliders.nose_width.toFixed(2)}`
                  : sliders.nose_width.toFixed(2)}
              </span>
            </div>
            <input
              type="range"
              disabled={!canEdit}
              min={-0.8}
              max={0.8}
              step={0.05}
              value={sliders.nose_width}
              onChange={(e) =>
                setSliders((s) => ({ ...s, nose_width: parseFloat(e.target.value) }))
              }
              className="w-full accent-emerald-400 cursor-pointer disabled:opacity-40"
            />
            <div className="flex justify-between text-[10px] text-slate-500">
              <span>◄ Slender Bridge</span>
              <span>Default</span>
              <span>Flared / Wide ►</span>
            </div>
          </div>

          {/* Mouth Width */}
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-200 font-semibold">{t.mouthWidthLabel}</span>
              <span className="font-mono text-emerald-400 font-bold">
                {sliders.mouth_width > 0
                  ? `+${sliders.mouth_width.toFixed(2)}`
                  : sliders.mouth_width.toFixed(2)}
              </span>
            </div>
            <input
              type="range"
              disabled={!canEdit}
              min={-0.8}
              max={0.8}
              step={0.05}
              value={sliders.mouth_width}
              onChange={(e) =>
                setSliders((s) => ({ ...s, mouth_width: parseFloat(e.target.value) }))
              }
              className="w-full accent-emerald-400 cursor-pointer disabled:opacity-40"
            />
            <div className="flex justify-between text-[10px] text-slate-500">
              <span>◄ Narrow Lips</span>
              <span>Default</span>
              <span>Wide Mouth ►</span>
            </div>
          </div>

          <button
            type="button"
            disabled={!activeCase || isProcessing || !canEdit}
            onClick={() => onApplyGeometry(sliders)}
            className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-400 to-teal-400 hover:from-emerald-300 hover:to-teal-300 text-slate-950 text-xs font-extrabold flex items-center justify-center gap-2 shadow-[0_0_20px_rgba(52,211,153,0.25)] disabled:opacity-40 transition"
          >
            <Wand2 className="w-4 h-4" />
            <span>{t.applyGeometryBtn}</span>
          </button>
        </div>

        {/* Manual Mask Brush Control */}
        <div className="space-y-2.5 bg-slate-950/70 border border-slate-800/90 rounded-2xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-cyan-400">
              2. {t.manualMaskBrush}
            </span>
            {customMaskBase64 && (
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                ✓ Custom Mask Ready
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400 leading-relaxed">
            Paint directly on the center sketch canvas to mark a custom zone (e.g., cheek scar, mole, or eyebrow) for targeted AI refinement.
          </p>
          <button
            type="button"
            disabled={!canEdit}
            onClick={onToggleBrush}
            className={`w-full py-2.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 border transition disabled:opacity-40 ${
              brushEnabled
                ? "bg-cyan-500/20 border-cyan-400 text-cyan-300 shadow-[0_0_15px_rgba(34,211,238,0.2)]"
                : "bg-slate-900 border-slate-700 text-slate-300 hover:border-cyan-400/50"
            }`}
          >
            <Brush className="w-3.5 h-3.5" />
            <span>{brushEnabled ? t.disableBrush : t.enableBrush}</span>
          </button>
        </div>

        {/* Direct Localized Region Triggers */}
        <div className="space-y-2.5 bg-slate-950/70 border border-slate-800/90 rounded-2xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-cyan-400">
              3. {t.isolatedRegenTitle}
            </span>
            <span className="text-[10px] text-slate-500">1-Click Redraw</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {[
              { id: "jawline", label: t.jawlineRegion },
              { id: "eyes", label: t.eyesRegion },
              { id: "nose", label: t.noseRegion },
              { id: "mouth", label: t.mouthRegion },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                disabled={!activeCase || isProcessing || !canEdit}
                onClick={() => onDirectRegionInpaint([item.id])}
                className="px-3 py-2.5 rounded-xl bg-slate-900 hover:bg-cyan-500/15 border border-slate-800 hover:border-cyan-500/40 text-xs font-semibold text-slate-200 hover:text-cyan-300 flex items-center justify-center gap-1.5 transition disabled:opacity-40"
              >
                <RefreshCw className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};
