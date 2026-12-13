export interface OfficerProfile {
  badge: string;
  name: string;
  role: string;
  clearance: string;
  pin?: string;
  permissions: string[];
}

export const DEFAULT_OFFICER_PROFILES: OfficerProfile[] = [
  {
    badge: "DET-4092",
    pin: "4092",
    name: "Det. Vikram Rathore",
    role: "Lead Forensic Composite Artist",
    clearance: "LEVEL-4 BIO-FORENSICS",
    permissions: ["create_case", "interview", "inpaint", "geometry", "export_4k", "verify_audit", "manage_officers"],
  },
  {
    badge: "INSP-8814",
    pin: "8814",
    name: "Insp. Ananya Deshmukh",
    role: "Homicide & Major Crimes Supervisor",
    clearance: "LEVEL-5 COMMAND",
    permissions: ["create_case", "interview", "inpaint", "geometry", "export_4k", "verify_audit", "manage_officers"],
  },
  {
    badge: "CSI-2190",
    pin: "2190",
    name: "Specialist Rohan Kulkarni",
    role: "Biometric Evidence Auditor (Read/Verify)",
    clearance: "LEVEL-3 CHAIN-OF-CUSTODY",
    permissions: ["verify_audit", "export_4k"],
  },
];

export const ALL_PERMISSIONS: { key: string; label: string }[] = [
  { key: "create_case", label: "Open new case files" },
  { key: "interview", label: "Conduct witness interviews" },
  { key: "inpaint", label: "Edit / inpaint composites" },
  { key: "geometry", label: "Adjust facial geometry" },
  { key: "export_4k", label: "Export 4K dossiers" },
  { key: "verify_audit", label: "Verify audit chain" },
  { key: "manage_officers", label: "Manage officer roles (admin)" },
];

export const BUILTIN_OFFICER_BADGES = new Set(DEFAULT_OFFICER_PROFILES.map((o) => o.badge));
const ROSTER_STORAGE_KEY = "mindsync_officer_roster_v1";

function loadRoster(): OfficerProfile[] {
  const roster = DEFAULT_OFFICER_PROFILES.map((o) => ({ ...o, permissions: [...o.permissions] }));
  try {
    const raw = typeof localStorage !== "undefined" ? localStorage.getItem(ROSTER_STORAGE_KEY) : null;
    if (raw) {
      const custom = JSON.parse(raw) as OfficerProfile[];
      for (const off of custom) {
        if (off && off.badge && !BUILTIN_OFFICER_BADGES.has(off.badge)) roster.push(off);
      }
    }
  } catch {
    // ignore storage errors
  }
  return roster;
}

/** Live officer roster (built-in + officers added through the portal). Mutated in place. */
export const OFFICER_PROFILES: OfficerProfile[] = loadRoster();

const rosterListeners = new Set<() => void>();

export function subscribeOfficerRoster(fn: () => void): () => void {
  rosterListeners.add(fn);
  return () => {
    rosterListeners.delete(fn);
  };
}

function persistRoster(): void {
  try {
    const custom = OFFICER_PROFILES.filter((o) => !BUILTIN_OFFICER_BADGES.has(o.badge));
    localStorage.setItem(ROSTER_STORAGE_KEY, JSON.stringify(custom));
  } catch {
    // ignore
  }
  rosterListeners.forEach((fn) => fn());
}

export function upsertOfficerLocal(officer: OfficerProfile): void {
  const idx = OFFICER_PROFILES.findIndex((o) => o.badge === officer.badge);
  if (idx >= 0) {
    OFFICER_PROFILES[idx] = { ...OFFICER_PROFILES[idx], ...officer, pin: officer.pin ?? OFFICER_PROFILES[idx].pin };
  } else {
    OFFICER_PROFILES.push(officer);
  }
  persistRoster();
}

export function removeOfficerLocal(badge: string): void {
  const idx = OFFICER_PROFILES.findIndex((o) => o.badge === badge);
  if (idx >= 0 && !BUILTIN_OFFICER_BADGES.has(badge)) {
    OFFICER_PROFILES.splice(idx, 1);
    persistRoster();
  }
}

export interface FacialAttributes {
  age: string;
  gender: string;
  ethnicity: string;
  face_shape_and_jawline: string;
  eyes: string;
  nose: string;
  mouth_and_lips: string;
  hair_and_facial_hair: string;
  distinguishing_marks: string;
  [key: string]: string;
}

export interface GeometrySliders {
  jaw_width: number;
  eye_spacing: number;
  nose_width: number;
  mouth_width: number;
}

export interface SketchVersion {
  id: number;
  case_id: string;
  version_number: number;
  action_type: string;
  target_regions: string[];
  prompt_used: string;
  attributes_snapshot: FacialAttributes;
  sketch_url: string;
  photo_url: string;
  mask_url?: string | null;
  seed: number;
  inference_ms: number;
  officer_badge: string;
  created_at: string;
}

export interface ChatTurn {
  role: "witness" | "interviewer";
  content: string;
  timestamp: string;
  target_regions?: string[];
  provider?: string;
}

export interface CaseDetail {
  id: string;
  title: string;
  witness_name: string;
  lead_officer_badge: string;
  lead_officer_name: string;
  seed: number;
  render_mode: "sketch" | "photo";
  lora_scale: number;
  attributes: FacialAttributes;
  geometry: GeometrySliders;
  chat_history: ChatTurn[];
  current_sketch_url?: string | null;
  current_photo_url?: string | null;
  current_mask_url?: string | null;
  high_res_export_url?: string | null;
  versions: SketchVersion[];
  created_at: string;
  updated_at: string;
}

export interface InterviewTurnResponse {
  interviewer_reply: string;
  updated_attributes: FacialAttributes;
  target_regions: string[];
  llm_provider: string;
  case: CaseDetail;
  generated_version?: SketchVersion | null;
}

export interface AuditLogEntry {
  id: number;
  case_id: string;
  officer_badge: string;
  officer_name: string;
  officer_role: string;
  action: string;
  ip_address: string;
  metadata: Record<string, unknown>;
  timestamp_utc: string;
  previous_hash: string;
  current_hash: string;
}

export interface AuditVerificationResult {
  case_id: string;
  verified: boolean;
  total_records: number;
  genesis_hash: string;
  head_hash: string;
  tampered_record_id?: number | null;
  details: string;
  checked_at_utc: string;
}

export interface ExportDossierResult {
  case_id: string;
  resolution: string;
  upscaled_image_url: string;
  dossier_png_url: string;
  dossier_pdf_url: string;
  chain_of_custody_hash: string;
  timestamp_utc: string;
}

export interface HealthStatus {
  status: string;
  device: string;
  mps_available: boolean;
  sdxl_model_id: string;
  sdxl_pipeline_loaded: boolean;
  lora_repo_id: string;
  groq_configured: boolean;
  esrgan_tile_size: number;
}

import { serverlessForensicBackend } from "./serverlessEngine";

const envVars = (import.meta as unknown as { env?: Record<string, string | undefined> }).env ?? {};
const REMOTE_BACKEND_URL = (envVars.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
const isHostedOnCloud =
  typeof window !== "undefined" &&
  (window.location.hostname.endsWith(".hf.space") || window.location.hostname.includes("huggingface.co"));

let activeOfficer: OfficerProfile = OFFICER_PROFILES[0];
let useServerlessMode = isHostedOnCloud && !REMOTE_BACKEND_URL;

export function setActiveOfficerHeader(officer: OfficerProfile): void {
  activeOfficer = officer;
}

export function getActiveOfficerHeader(): OfficerProfile {
  return activeOfficer;
}

function resolveOutputUrls<T>(obj: T, baseUrl: string): T {
  if (!baseUrl || !obj || typeof obj !== "object") return obj;
  if (Array.isArray(obj)) {
    return obj.map((item) => resolveOutputUrls(item, baseUrl)) as unknown as T;
  }
  const clone: Record<string, unknown> = { ...(obj as Record<string, unknown>) };
  for (const [key, val] of Object.entries(clone)) {
    if (typeof val === "string" && val.startsWith("/outputs/")) {
      clone[key] = `${baseUrl}${val}`;
    } else if (val && typeof val === "object") {
      clone[key] = resolveOutputUrls(val, baseUrl);
    }
  }
  return clone as T;
}

async function apiRequest<T>(path: string, options: RequestInit = {}, fallbackFn?: () => Promise<T>): Promise<T> {
  if (useServerlessMode && fallbackFn) {
    return fallbackFn();
  }

  const baseUrl = isHostedOnCloud ? REMOTE_BACKEND_URL : "";
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "X-Officer-Badge": activeOfficer.badge,
    "X-Officer-Name": activeOfficer.name,
    "X-Officer-Role": activeOfficer.role,
    ...(options.headers as Record<string, string> | undefined),
  };

  try {
    const response = await fetch(`${baseUrl}${path}`, {
      ...options,
      headers,
    });

    if (!response.ok) {
      if (fallbackFn && (response.status === 404 || response.status >= 500 || response.status === 530)) {
        useServerlessMode = true;
        return fallbackFn();
      }
      const errText = await response.text();
      throw new Error(errText || `HTTP Error ${response.status}`);
    }
    const contentType = response.headers.get("content-type") || "";
    if (!contentType.includes("application/json") && fallbackFn) {
      useServerlessMode = true;
      return fallbackFn();
    }
    const jsonData = (await response.json()) as T;
    return resolveOutputUrls(jsonData, baseUrl);
  } catch (err) {
    if (fallbackFn) {
      useServerlessMode = true;
      return fallbackFn();
    }
    throw err;
  }
}

export const forensicApi = {
  loginOfficer: (badge: string, pin: string) =>
    apiRequest<OfficerProfile & { token: string }>(
      "/api/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ badge, pin }),
      },
      () => serverlessForensicBackend.loginOfficer(badge, pin)
    ),

  transcribeSpeechAudio: async (audioBlob: Blob, language: string): Promise<{ text: string; provider: string }> => {
    const formData = new FormData();
    formData.append("file", audioBlob, "witness.webm");
    formData.append("language", language);

    const baseUrl = isHostedOnCloud ? REMOTE_BACKEND_URL : "";
    const response = await fetch(`${baseUrl}/api/speech/transcribe`, {
      method: "POST",
      headers: {
        "X-Officer-Badge": activeOfficer.badge,
        "X-Officer-Name": activeOfficer.name,
        "X-Officer-Role": activeOfficer.role,
      },
      body: formData,
    });
    if (!response.ok) {
      const errText = await response.text();
      throw new Error(errText || `HTTP Error ${response.status}`);
    }
    return response.json();
  },

  listOfficers: async (): Promise<OfficerProfile[]> => {
    const remote = await apiRequest<OfficerProfile[] | null>("/api/officers", {}, async () => null);
    if (Array.isArray(remote)) {
      for (const off of remote) upsertOfficerLocal(off);
    }
    return [...OFFICER_PROFILES];
  },

  createOfficer: async (officer: OfficerProfile): Promise<OfficerProfile> => {
    const badge = officer.badge.trim().toUpperCase();
    if (OFFICER_PROFILES.some((o) => o.badge === badge)) {
      throw new Error(`Officer badge ${badge} already exists.`);
    }
    const payload = { ...officer, badge };
    const baseUrl = isHostedOnCloud ? REMOTE_BACKEND_URL : "";
    if (!useServerlessMode) {
      try {
        const resp = await fetch(`${baseUrl}/api/officers`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Officer-Badge": activeOfficer.badge,
            "X-Officer-Name": activeOfficer.name,
            "X-Officer-Role": activeOfficer.role,
          },
          body: JSON.stringify(payload),
        });
        if (resp.status === 403 || resp.status === 409 || resp.status === 422) {
          const txt = await resp.text();
          let msg = txt;
          try {
            const d = JSON.parse(txt).detail;
            msg = typeof d === "string" ? d : JSON.stringify(d);
          } catch {
            // keep raw text
          }
          throw new Error(msg || `HTTP ${resp.status}`);
        }
      } catch (err) {
        if (err instanceof Error && !(err instanceof TypeError)) throw err;
        // backend unreachable -> store locally only
      }
    }
    upsertOfficerLocal(payload);
    return payload;
  },

  deleteOfficer: async (badge: string): Promise<void> => {
    if (BUILTIN_OFFICER_BADGES.has(badge)) throw new Error("Built-in officer accounts cannot be removed.");
    if (badge === activeOfficer.badge) throw new Error("You cannot remove your own account.");
    const baseUrl = isHostedOnCloud ? REMOTE_BACKEND_URL : "";
    if (!useServerlessMode) {
      try {
        await fetch(`${baseUrl}/api/officers/${encodeURIComponent(badge)}`, {
          method: "DELETE",
          headers: {
            "X-Officer-Badge": activeOfficer.badge,
            "X-Officer-Name": activeOfficer.name,
            "X-Officer-Role": activeOfficer.role,
          },
        });
      } catch {
        // backend unreachable -> remove locally only
      }
    }
    removeOfficerLocal(badge);
  },

  getHealth: () => apiRequest<HealthStatus>("/api/health", {}, () => serverlessForensicBackend.getHealth()),

  listCases: () =>
    apiRequest<CaseDetail[]>("/api/cases", {}, () => serverlessForensicBackend.listCases(activeOfficer)),

  getCase: (caseId: string, logAccess = true) =>
    apiRequest<CaseDetail>(
      `/api/cases/${encodeURIComponent(caseId)}?log_access=${logAccess}`,
      {},
      () => serverlessForensicBackend.getCase(caseId, activeOfficer, logAccess)
    ),

  createCase: (payload: {
    title: string;
    witness_name: string;
    seed?: number;
    initial_description?: string;
  }) =>
    apiRequest<CaseDetail>(
      "/api/cases",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      () => serverlessForensicBackend.createCase(payload, activeOfficer)
    ),

  sendWitnessChat: (
    caseId: string,
    payload: {
      message: string;
      forced_target_region?: string | null;
      auto_generate?: boolean;
      language?: string;
    }
  ) =>
    apiRequest<InterviewTurnResponse>(
      `/api/cases/${encodeURIComponent(caseId)}/chat`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      () => serverlessForensicBackend.sendWitnessChat(caseId, payload, activeOfficer)
    ),

  generateOrInpaint: (
    caseId: string,
    payload: {
      target_regions: string[];
      custom_mask_base64?: string | null;
      lora_scale?: number;
      seed?: number;
      attributes_override?: Record<string, string>;
    }
  ) =>
    apiRequest<CaseDetail>(
      `/api/cases/${encodeURIComponent(caseId)}/generate`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      () => serverlessForensicBackend.generateOrInpaint(caseId, payload, activeOfficer)
    ),

  applyGeometrySliders: (
    caseId: string,
    payload: GeometrySliders & {
      custom_mask_base64?: string | null;
      refine_with_sdxl?: boolean;
    }
  ) =>
    apiRequest<CaseDetail>(
      `/api/cases/${encodeURIComponent(caseId)}/geometry`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      () => serverlessForensicBackend.applyGeometrySliders(caseId, payload, activeOfficer)
    ),

  toggleMode: (caseId: string, renderMode: "sketch" | "photo", loraScale: number) =>
    apiRequest<CaseDetail>(
      `/api/cases/${encodeURIComponent(caseId)}/mode`,
      {
        method: "POST",
        body: JSON.stringify({
          render_mode: renderMode,
          lora_scale: loraScale,
        }),
      },
      () => serverlessForensicBackend.toggleMode(caseId, renderMode, loraScale, activeOfficer)
    ),

  exportHighResDossier: (caseId: string) =>
    apiRequest<ExportDossierResult>(
      `/api/cases/${encodeURIComponent(caseId)}/export`,
      {
        method: "POST",
      },
      () => serverlessForensicBackend.exportHighResDossier(caseId, activeOfficer)
    ),

  getAuditLogs: (caseId: string) =>
    apiRequest<AuditLogEntry[]>(
      `/api/cases/${encodeURIComponent(caseId)}/audit`,
      {},
      () => serverlessForensicBackend.getAuditLogs(caseId, activeOfficer)
    ),

  verifyAuditChain: (caseId: string) =>
    apiRequest<AuditVerificationResult>(
      `/api/cases/${encodeURIComponent(caseId)}/audit/verify`,
      {},
      () => serverlessForensicBackend.verifyAuditChain(caseId, activeOfficer)
    ),
};

