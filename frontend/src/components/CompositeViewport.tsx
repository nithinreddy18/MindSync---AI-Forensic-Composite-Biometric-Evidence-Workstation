import React, { useState, useRef, useEffect } from "react";
import {
  Layers,
  Image as ImageIcon,
  PenTool,
  Clock,
  CheckCircle2,
  Brush,
  Trash2,
  SplitSquareHorizontal,
  ZoomIn,
  ZoomOut,
  RotateCcw,
} from "lucide-react";
import { CaseDetail, SketchVersion } from "../api";
import { LanguageCode, TRANSLATIONS } from "../i18n";

interface CompositeViewportProps {
  activeCase: CaseDetail | null;
  selectedVersion: SketchVersion | null;
  isProcessing: boolean;
  brushEnabled: boolean;
  language: LanguageCode;
  onSelectVersion: (v: SketchVersion) => void;
  onToggleMode: (mode: "sketch" | "photo", loraScale: number) => void;
  onMaskBrushChange: (maskBase64: string | null) => void;
}

export const CompositeViewport: React.FC<CompositeViewportProps> = ({
  activeCase,
  selectedVersion,
  isProcessing,
  brushEnabled,
  language,
  onSelectVersion,
  onToggleMode,
  onMaskBrushChange,
}) => {
  const t = TRANSLATIONS[language];
  const [showMaskOverlay, setShowMaskOverlay] = useState(false);
  const [splitCompareMode, setSplitCompareMode] = useState(false);
  const [splitPos, setSplitPos] = useState(50);
  const [zoom, setZoom] = useState(1.0);
  const [loraScale, setLoraScale] = useState(activeCase?.lora_scale ?? 0.75);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [isDrawing, setIsDrawing] = useState(false);

  useEffect(() => {
    if (activeCase) {
      setLoraScale(activeCase.lora_scale);
    }
  }, [activeCase?.id, activeCase?.lora_scale]);

  const currentRenderMode = activeCase?.render_mode || "sketch";
  const activeSketchUrl = selectedVersion?.sketch_url || activeCase?.current_sketch_url;
  const activePhotoUrl = selectedVersion?.photo_url || activeCase?.current_photo_url;
  const activeMaskUrl = selectedVersion?.mask_url || activeCase?.current_mask_url;

  const displayUrl = currentRenderMode === "sketch" ? activeSketchUrl : activePhotoUrl;
  const withCacheBust = (url?: string | null) =>
    !url ? "" : url.startsWith("data:") ? url : `${url}?t=${selectedVersion?.id || activeCase?.updated_at || ""}`;

  const clearBrushCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
    onMaskBrushChange(null);
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!brushEnabled) return;
    setIsDrawing(true);
    drawStroke(e);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!brushEnabled || !isDrawing) return;
    drawStroke(e);
  };

  const handlePointerUp = () => {
    if (!brushEnabled || !isDrawing) return;
    setIsDrawing(false);
    const canvas = canvasRef.current;
    if (canvas) {
      onMaskBrushChange(canvas.toDataURL("image/png"));
    }
  };

  const drawStroke = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * canvas.width;
    const y = ((e.clientY - rect.top) / rect.height) * canvas.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.fillStyle = "rgba(255, 255, 255, 1.0)";
    ctx.beginPath();
    ctx.arc(x, y, 28, 0, Math.PI * 2);
    ctx.fill();
  };

  return (
    <section className="glass-panel rounded-2xl flex flex-col h-[780px] overflow-hidden">
      {/* Step 2 Header & Mode Switcher Bar */}
      <div className="px-4 py-3 border-b border-slate-800/90 bg-slate-950/75 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-emerald-500/15 border border-emerald-400/40 flex items-center justify-center text-emerald-400 font-mono text-xs font-extrabold">
            02
          </div>
          <div className="inline-flex rounded-xl p-0.5 bg-slate-900 border border-slate-800">
            <button
              type="button"
              onClick={() => {
                setSplitCompareMode(false);
                onToggleMode("sketch", loraScale);
              }}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                !splitCompareMode && currentRenderMode === "sketch"
                  ? "bg-cyan-400 text-slate-950 shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <PenTool className="w-3.5 h-3.5" />
              <span>{t.sketchMode}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setSplitCompareMode(false);
                onToggleMode("photo", loraScale);
              }}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                !splitCompareMode && currentRenderMode === "photo"
                  ? "bg-emerald-400 text-slate-950 shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <ImageIcon className="w-3.5 h-3.5" />
              <span>{t.photoMode}</span>
            </button>
            <button
              type="button"
              onClick={() => setSplitCompareMode((v) => !v)}
              title="Compare Sketch & Photo side-by-side with interactive slider"
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                splitCompareMode
                  ? "bg-purple-400 text-slate-950 shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <SplitSquareHorizontal className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Split Compare</span>
            </button>
          </div>
        </div>

        {/* Right Controls: Mask Overlay + Graphite Depth */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowMaskOverlay((v) => !v)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
              showMaskOverlay
                ? "bg-emerald-500/20 text-emerald-300 border-emerald-400 shadow-[0_0_12px_rgba(52,211,153,0.25)]"
                : "bg-slate-900 text-slate-300 border-slate-700 hover:border-cyan-500/40"
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            <span>{showMaskOverlay ? t.hideMask : t.showMask}</span>
          </button>

          <div className="hidden xl:flex items-center gap-1.5 bg-slate-900 border border-slate-800 rounded-xl px-2.5 py-1 text-xs">
            <span className="text-[10px] text-slate-400">{t.charcoalIntensity}</span>
            <input
              type="range"
              min={0.2}
              max={1.2}
              step={0.05}
              value={loraScale}
              onChange={(e) => setLoraScale(parseFloat(e.target.value))}
              onMouseUp={() => onToggleMode(currentRenderMode, loraScale)}
              onTouchEnd={() => onToggleMode(currentRenderMode, loraScale)}
              className="w-16 accent-cyan-400 cursor-pointer"
            />
            <span className="font-mono text-[11px] text-cyan-400 font-bold">
              {loraScale.toFixed(2)}
            </span>
          </div>
        </div>
      </div>

      {/* Main 1024x1024 Interactive Forensic Canvas */}
      <div className="relative flex-1 bg-slate-950/90 flex items-center justify-center overflow-hidden p-4">
        {/* Top HUD Status Bar */}
        <div className="pointer-events-none absolute top-3 left-4 right-4 z-10 flex items-center justify-between">
          <div className="px-2.5 py-1 rounded-lg bg-slate-950/85 border border-slate-800 font-mono text-[10px] text-slate-300 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-cyan-400" />
            <span>1024×1024 PX</span>
            <span>•</span>
            <span>SEED #{activeCase?.seed}</span>
          </div>

          {selectedVersion && (
            <div className="px-2.5 py-1 rounded-lg bg-slate-950/85 border border-emerald-500/30 font-mono text-[10px] text-emerald-400 flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>
                v{selectedVersion.version_number} ({selectedVersion.target_regions.join(", ")}) •{" "}
                {(selectedVersion.inference_ms / 1000).toFixed(1)}s
              </span>
            </div>
          )}
        </div>

        {/* Zoom Controls Floating Pill */}
        <div className="absolute bottom-3 right-4 z-10 flex items-center gap-1 bg-slate-950/90 border border-slate-800 rounded-xl p-1">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(1.0, +(z - 0.25).toFixed(2)))}
            title="Zoom Out"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <span className="font-mono text-[10px] text-cyan-300 px-1.5">
            {Math.round(zoom * 100)}%
          </span>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(2.0, +(z + 0.25).toFixed(2)))}
            title="Zoom In"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          {zoom > 1.0 && (
            <button
              type="button"
              onClick={() => setZoom(1.0)}
              title="Reset Zoom"
              className="p-1.5 rounded-lg text-slate-400 hover:text-cyan-300 transition"
            >
              <RotateCcw className="w-3 h-3" />
            </button>
          )}
        </div>

        {displayUrl ? (
          <div className="relative w-full max-w-[495px] aspect-square rounded-2xl overflow-hidden border-2 border-slate-800/90 shadow-[0_0_50px_rgba(0,0,0,0.9)]">
            {/* Either Split-Screen Sketch vs Photo Curtain OR Standard View */}
            {splitCompareMode && activeSketchUrl && activePhotoUrl ? (
              <div
                className="relative w-full h-full select-none"
                style={{ transform: `scale(${zoom})`, transformOrigin: "center center" }}
              >
                {/* Bottom Layer: Photo Mugshot */}
                <img
                  src={withCacheBust(activePhotoUrl)}
                  alt="Forensic Photo Representation"
                  className="absolute inset-0 w-full h-full object-cover"
                />
                {/* Top Clipped Layer: Graphite Sketch */}
                <div
                  className="absolute inset-0 overflow-hidden"
                  style={{ clipPath: `inset(0 ${100 - splitPos}% 0 0)` }}
                >
                  <img
                    src={withCacheBust(activeSketchUrl)}
                    alt="Forensic Graphite Sketch"
                    className="w-full h-full object-cover"
                  />
                </div>
                {/* Vertical Divider Handle */}
                <div
                  className="absolute top-0 bottom-0 w-0.5 bg-cyan-400 shadow-[0_0_12px_rgba(34,211,238,0.9)] pointer-events-none"
                  style={{ left: `${splitPos}%` }}
                >
                  <div className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 px-2 py-1 rounded-full bg-cyan-400 text-slate-950 font-mono text-[9px] font-extrabold shadow">
                    ◄►
                  </div>
                </div>
                {/* Invisible Range Slider Over Viewport */}
                <input
                  type="range"
                  aria-label="Split Screen Sketch vs Photo Comparison Slider"
                  min={5}
                  max={95}
                  value={splitPos}
                  onChange={(e) => setSplitPos(Number(e.target.value))}
                  className="absolute inset-0 w-full h-full opacity-0 cursor-ew-resize z-20"
                />
                <div className="absolute bottom-3 left-3 bg-slate-950/90 border border-cyan-500/40 px-2.5 py-1 rounded-lg text-[10px] font-mono text-cyan-300 pointer-events-none">
                  ◄ SKETCH ({splitPos}%) | PHOTO ({100 - splitPos}%) ►
                </div>
              </div>
            ) : (
              <img
                src={withCacheBust(displayUrl)}
                alt="Forensic Suspect Composite"
                style={{ transform: `scale(${zoom})`, transformOrigin: "center center" }}
                className="w-full h-full object-cover select-none transition-transform duration-200"
              />
            )}

            {/* Live MediaPipe 468-Landmark Feathered Mask Overlay */}
            {showMaskOverlay && activeMaskUrl && (
              <div className="absolute inset-0 pointer-events-none">
                <img
                  src={withCacheBust(activeMaskUrl)}
                  alt="MediaPipe Inpaint Region Mask"
                  className="w-full h-full object-cover mix-blend-screen opacity-65 filter hue-rotate-90"
                />
                <div className="absolute bottom-3 left-3 bg-slate-950/90 border border-emerald-400/60 px-3 py-1 rounded-lg text-[10px] font-mono text-emerald-300">
                  468-LANDMARK FEATHERED INPAINT MASK (31×31 GAUSSIAN)
                </div>
              </div>
            )}

            {/* Interactive Manual Mask Brush Canvas */}
            <canvas
              ref={canvasRef}
              width={512}
              height={512}
              onPointerDown={handlePointerDown}
              onPointerMove={handlePointerMove}
              onPointerUp={handlePointerUp}
              className={`absolute inset-0 w-full h-full ${
                brushEnabled
                  ? "cursor-crosshair opacity-55 bg-cyan-500/5 z-20"
                  : "pointer-events-none opacity-0"
              }`}
            />

            {brushEnabled && (
              <div className="absolute top-12 left-3 right-3 z-30 flex items-center justify-between bg-slate-950/95 border border-cyan-400/60 rounded-xl px-3 py-1.5 text-xs text-cyan-300 shadow-lg">
                <span className="flex items-center gap-1.5 font-semibold">
                  <Brush className="w-3.5 h-3.5 text-cyan-400" />
                  Paint over the area on the face you want to modify
                </span>
                <button
                  type="button"
                  onClick={clearBrushCanvas}
                  className="flex items-center gap-1 text-rose-400 hover:text-rose-300 font-bold"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Clear</span>
                </button>
              </div>
            )}

            {/* Futuristic Laser Scanline During Synthesis */}
            {isProcessing && (
              <div className="absolute inset-0 bg-slate-950/80 backdrop-blur-sm flex flex-col items-center justify-center gap-3 z-30 overflow-hidden">
                <div className="pointer-events-none absolute inset-x-0 top-0 h-16 bg-gradient-to-b from-cyan-400/35 to-transparent animate-scanline" />
                <div className="w-12 h-12 rounded-full border-2 border-cyan-400 border-t-transparent animate-spin" />
                <div className="text-xs text-cyan-300 font-bold tracking-wide">
                  Synthesizing Forensic Composite...
                </div>
                <div className="font-mono text-[11px] text-slate-400">
                  Unmasked Facial Landmarks Locked 100% to Seed #{activeCase?.seed}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="text-center text-xs text-slate-500">
            No composite generated yet. Describe suspect attributes in Step 01 to begin.
          </div>
        )}
      </div>

      {/* Bottom Version Timeline Scrubber */}
      <div className="px-4 py-3 border-t border-slate-800/90 bg-slate-950/90">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-200">
            <Clock className="w-3.5 h-3.5 text-cyan-400" />
            <span>
              {t.versionTimeline} ({activeCase?.versions.length || 0})
            </span>
          </div>
          {selectedVersion && (
            <span className="text-[11px] font-semibold text-emerald-400">
              Active Revision: v{selectedVersion.version_number} •{" "}
              {selectedVersion.target_regions.join(", ").replace(/_/g, " ")}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2.5 overflow-x-auto pb-1">
          {activeCase?.versions.map((ver) => {
            const isSelected = selectedVersion?.id === ver.id;
            const thumbUrl = currentRenderMode === "sketch" ? ver.sketch_url : ver.photo_url;
            return (
              <button
                key={ver.id}
                type="button"
                onClick={() => onSelectVersion(ver)}
                className={`group relative flex items-center gap-2.5 p-1.5 rounded-xl border text-left shrink-0 transition ${
                  isSelected
                    ? "bg-cyan-500/15 border-cyan-400 shadow-[0_0_15px_rgba(34,211,238,0.2)]"
                    : "bg-slate-900/90 border-slate-800 hover:border-slate-700"
                }`}
              >
                <img
                  src={thumbUrl}
                  alt={`V${ver.version_number}`}
                  className="w-11 h-11 rounded-lg object-cover border border-slate-700"
                />
                <div className="pr-1.5">
                  <div className="text-xs font-bold text-slate-100 flex items-center gap-1.5">
                    <span>v{ver.version_number}</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-cyan-300 capitalize">
                      {ver.target_regions[0]?.replace("_", " ")}
                    </span>
                  </div>
                  <div className="text-[10px] text-slate-400">
                    {ver.officer_badge} • {(ver.inference_ms / 1000).toFixed(1)}s
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
};
