import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx

from config import settings
from database import DEFAULT_FACIAL_STATE

logger = logging.getLogger(__name__)

VALID_REGIONS = {"none", "jawline", "eyes", "nose", "mouth", "hair", "full_face"}

LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "te": "Telugu (తెలుగు)",
    "ta": "Tamil (தமிழ்)",
    "es": "Spanish (Español)",
    "fr": "French (Français)",
}

SYSTEM_PROMPT = """You are an elite Multilingual Forensic Composite Artist and Cognitive Interview Specialist assisting law enforcement.
Your task is to interview an eyewitness (who may speak in English, Hindi, Kannada, Telugu, Tamil, Spanish, French, or any other language), extract structured suspect facial descriptions, and determine which exact facial region(s) changed in this turn.

You MUST return ONLY a valid JSON object matching this exact schema:
{
  "interviewer_reply": "Empathetic, calm forensic artist reply written in the requested `response_language` acknowledging the witness's description and asking 1-2 targeted clarifying questions about remaining facial features.",
  "updated_attributes": {
    "age": "...",
    "gender": "...",
    "ethnicity": "...",
    "face_shape_and_jawline": "...",
    "eyes": "...",
    "nose": "...",
    "mouth_and_lips": "...",
    "hair_and_facial_hair": "...",
    "distinguishing_marks": "..."
  },
  "target_regions": ["jawline" | "eyes" | "nose" | "mouth" | "hair" | "full_face" | "none"],
  "translated_witness_statement": "If response_language is English and the witness spoke or typed in Telugu, Hindi, or any non-English language, provide the natural fluent English translation here. Otherwise keep original."
}

CRITICAL RULES:
1. `interviewer_reply` MUST be written naturally in the language specified by `response_language` (e.g., if `response_language` is Kannada, reply in Kannada script; if Hindi, reply in Hindi; if English, reply in English).
2. `updated_attributes` values MUST ALWAYS be translated into concise, descriptive ENGLISH so the SDXL diffusion prompt compiler can render them accurately!
3. If this is the witness's first overall description or they describe 3+ major regions at once, or change age/gender/ethnicity, include `"full_face"` in `target_regions`.
4. If the witness is refining specific localized features on an existing sketch (e.g. "make his nose wider and jawline rounder"), return ONLY the modified regions, such as `["nose", "jawline"]`.
5. Valid values in `target_regions` are strictly: `"jawline"`, `"eyes"`, `"nose"`, `"mouth"`, `"hair"`, `"full_face"`, `"none"`.
6. If the witness is describing a new overall suspect (e.g., specifying age/gender/overall look or starting fresh), DO NOT carry over old scars, beards, hooked noses, or receding hairlines from `current_facial_state` unless explicitly mentioned in `witness_statement`—reset unmentioned fields to clean neutral defaults (`"none reported"` for marks, `"straight nasal bridge"`, `"clean-shaven"`, etc.). Only preserve prior attributes when doing a targeted single-feature refinement!
7. Be 100% literal and faithful to the witness's exact words—never invent or hallucinate scars, glasses, beards, or facial traits that the witness did not state.
8. When `response_language` is English, `translated_witness_statement` MUST ALWAYS be in English so English is written for the witness statement, even if the witness spoke or wrote in Telugu, Hindi, or another regional language!
"""


def compile_sdxl_prompt(attributes: Dict[str, str], render_mode: str = "sketch") -> Tuple[str, str]:
    """
    Compiles the structured JSON facial state into a concise, high-signal (<75 CLIP tokens)
    SDXL Lightning prompt and negative prompt tailored for authentic hand-drawn police forensic composite sketches.
    """
    age = (attributes.get("age") or "mid 30s").strip()
    gender = (attributes.get("gender") or "male").strip()
    ethnicity = (attributes.get("ethnicity") or "").strip()
    jaw = (attributes.get("face_shape_and_jawline") or "oval face, proportionate jawline").strip()
    eyes_desc = (attributes.get("eyes") or "natural eyes, neutral gaze").strip()
    nose = (attributes.get("nose") or "straight nose").strip()
    mouth = (attributes.get("mouth_and_lips") or "neutral lips").strip()
    hair = (attributes.get("hair_and_facial_hair") or "short dark hair, clean-shaven").strip()
    marks = (attributes.get("distinguishing_marks") or "").strip()

    # Prevent contradictory attribute bleed (e.g., female with stubble, or bald with wavy hair)
    if gender.lower() in ("female", "woman", "girl"):
        hair = re.sub(r"\b(stubble|beard|mustache|moustache|5 o'clock shadow|goatee)\b", "", hair, flags=re.I).strip(" ,")
    if any(k in hair.lower() for k in ["clean-shaven", "clean shaven", "no beard", "shaved face"]):
        hair = re.sub(r"\b(light stubble|thick 5 o'clock shadow|stubble|heavy beard)\b", "", hair, flags=re.I).strip(" ,")
    if "bald" in hair.lower() and "receding" not in hair.lower():
        hair = re.sub(r"\b(wavy hair|curly hair|long hair|short dark hair)\b", "bald head", hair, flags=re.I).strip(" ,")

    eth_str = f"{ethnicity} " if ethnicity and ethnicity.lower() not in ("unspecified", "unknown", "none") else ""
    marks_str = (
        f", {marks}"
        if marks and marks.lower() not in ("none", "none reported", "n/a", "no scars", "no marks")
        else ""
    )

    core_subject = (
        f"front-facing police composite portrait of a {age} {eth_str}{gender}, "
        f"{hair}, {jaw}, {eyes_desc}, {nose}, {mouth}{marks_str}"
    )

    if render_mode == "sketch":
        prompt = (
            f"{core_subject}, hand-drawn forensic graphite pencil sketch on white paper, "
            f"fine charcoal shading, symmetrical front mugshot, high anatomical accuracy"
        )
    else:
        prompt = (
            f"{core_subject}, realistic police mugshot photograph, "
            f"neutral studio lighting, sharp focus, plain light background, looking directly at camera"
        )

    negative_prompt = (
        "cartoon, vector art, clip art, 3d render, anime, painting, color, side profile, tilted head, "
        "asymmetric eyes, double face, deformed, bad anatomy, blurry, watermark, text, hat, sunglasses"
    )
    return prompt, negative_prompt


def _extract_json_block(raw_text: str) -> Dict[str, Any]:
    """Extracts JSON object reliably even if wrapped in markdown fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _rule_based_fallback_parser(
    message: str,
    current_attributes: Dict[str, str],
    has_existing_sketch: bool,
    forced_region: Optional[str] = None,
) -> Tuple[str, Dict[str, str], List[str]]:
    """
    Deterministic NLP fallback when both Groq API and local Ollama are unreachable.
    Accurately updates the JSON facial state and detects target edit regions.
    """
    updated = dict(DEFAULT_FACIAL_STATE)
    updated.update(current_attributes or {})
    msg_lower = message.lower()
    detected_regions: List[str] = []

    # Gender & Age detection
    if any(w in msg_lower for w in ["female", "woman", "lady", "girl"]):
        updated["gender"] = "female"
    elif any(w in msg_lower for w in ["male", "man", "guy"]):
        updated["gender"] = "male"

    age_match = re.search(r"\b(early|mid|late)?\s*(\d{2}s|\d{2}\s*years?\s*old)\b", msg_lower)
    if age_match:
        updated["age"] = age_match.group(0).strip()

    for eth in [
        "middle eastern",
        "caucasian",
        "white",
        "black",
        "african",
        "south asian",
        "indian",
        "east asian",
        "asian",
        "hispanic",
        "latino",
        "mediterranean",
    ]:
        if eth in msg_lower:
            updated["ethnicity"] = eth.title()

    # Region-specific extraction
    sentences = re.split(r"[.,;]|(?:\band\b)", message)
    for clause in sentences:
        c_low = clause.lower().strip()
        if not c_low:
            continue
        if any(k in c_low for k in ["jaw", "chin", "cheek", "face shape", "gaunt", "round face", "angular", "chubby", "square"]):
            updated["face_shape_and_jawline"] = clause.strip()
            if "jawline" not in detected_regions:
                detected_regions.append("jawline")
        if any(k in c_low for k in ["eye", "brow", "eyebrow", "gaze", "stare", "squint", "lid"]):
            updated["eyes"] = clause.strip()
            if "eyes" not in detected_regions:
                detected_regions.append("eyes")
        if any(k in c_low for k in ["nose", "nostril", "bridge", "hooked", "aquiline", "snub", "crooked"]):
            updated["nose"] = clause.strip()
            if "nose" not in detected_regions:
                detected_regions.append("nose")
        if any(k in c_low for k in ["mouth", "lip", "smile", "frown", "moustache", "teeth"]):
            updated["mouth_and_lips"] = clause.strip()
            if "mouth" not in detected_regions:
                detected_regions.append("mouth")
        if any(k in c_low for k in ["hair", "bald", "receding", "beard", "stubble", "goatee", "shaved", "mustache", "curls", "wavy"]):
            updated["hair_and_facial_hair"] = clause.strip()
            if "hair" not in detected_regions:
                detected_regions.append("hair")
        if any(k in c_low for k in ["scar", "tattoo", "mole", "birthmark", "freckle", "bruise", "piercing", "wrinkle"]):
            updated["distinguishing_marks"] = clause.strip()
            if "jawline" not in detected_regions:
                detected_regions.append("jawline")

    if forced_region and forced_region in VALID_REGIONS and forced_region != "none":
        detected_regions = [forced_region]
    elif not has_existing_sketch or len(detected_regions) >= 3 or not detected_regions:
        detected_regions = ["full_face"]

    region_names = ", ".join(r.replace("_", " ") for r in detected_regions)
    reply = (
        f"Understood. I've updated the suspect profile and isolated the [{region_names}] region(s) for synthesis. "
        f"Take a close look at the updated composite—how do the proportions of the eyes, nasal bridge, and jawline compare to your memory?"
    )
    return reply, updated, detected_regions


def translate_to_english_if_needed(text: str, target_lang: str) -> str:
    """
    If target_lang is 'en' and text contains non-Latin characters (e.g. Telugu, Hindi, Kannada, Tamil),
    translates the statement into clear, natural English so that English is written in the witness chat.
    """
    if not text or target_lang != "en":
        return text
    # Check for Telugu, Devanagari, Kannada, Tamil, etc.
    if not re.search(r"[\u0C00-\u0C7F\u0900-\u097F\u0C80-\u0CFF\u0B80-\u0BFF\u0600-\u06FF\u4E00-\u9FFF]", text):
        return text

    if settings.GROQ_API_KEY and settings.GROQ_API_KEY != "your_groq_api_key_here":
        for model in ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"]:
            try:
                from groq import Groq

                client = Groq(api_key=settings.GROQ_API_KEY)
                resp = client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a forensic composite interview translator. "
                                "Translate the witness statement into concise, natural English mugshot suspect description. "
                                "Return ONLY the English translation with no quotes or meta-commentary."
                            ),
                        },
                        {"role": "user", "content": text},
                    ],
                    temperature=0.0,
                    max_tokens=250,
                )
                res = resp.choices[0].message.content.strip().strip('"').strip("'")
                if res and len(res) > 3:
                    return res
            except Exception as e:
                logger.warning("Groq translation failed with %s: %s", model, e)
    return text


async def process_witness_statement(
    message: str,
    current_attributes: Dict[str, str],
    chat_history: List[Dict[str, Any]],
    has_existing_sketch: bool,
    forced_target_region: Optional[str] = None,
    language: str = "en",
) -> Tuple[str, Dict[str, str], List[str], str, str]:
    """
    Processes a witness statement through:
    1. Groq Fast LLM (`qwen/qwen3.8-27b` / `openai/gpt-oss-120b`) via Groq Free Tier SDK
    2. Automatic fallback to local Ollama (`llama3.2:3b`) if offline or key missing
    3. Deterministic forensic NLP parser fallback if both are unavailable
    Returns: (interviewer_reply, updated_attributes, target_regions, provider_name, final_witness_statement)
    """
    lang_label = LANGUAGE_NAMES.get(language, "English")
    user_context = json.dumps(
        {
            "has_existing_sketch": has_existing_sketch,
            "current_facial_state": current_attributes,
            "forced_target_region": forced_target_region,
            "response_language": lang_label,
            "witness_statement": message,
        },
        ensure_ascii=False,
        indent=2,
    )

    messages_payload = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in chat_history[-6:]:
        role = "user" if turn.get("role") == "witness" else "assistant"
        messages_payload.append({"role": role, "content": turn.get("content", "")})
    messages_payload.append({"role": "user", "content": user_context})

    # Stage 1: Try Groq API models
    if settings.GROQ_API_KEY and settings.GROQ_API_KEY != "your_groq_api_key_here":
        from groq import Groq

        client = Groq(api_key=settings.GROQ_API_KEY)
        candidate_models = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b", settings.GROQ_MODEL]
        for model_id in candidate_models:
            try:
                completion = client.chat.completions.create(
                    model=model_id,
                    messages=messages_payload,
                    temperature=0.2,
                    max_tokens=900,
                    response_format={"type": "json_object"},
                )
                raw_content = completion.choices[0].message.content or "{}"
                parsed = _extract_json_block(raw_content)
                reply, attrs, regs, prov = _sanitize_llm_output(
                    parsed,
                    current_attributes,
                    has_existing_sketch,
                    forced_target_region,
                    provider=f"Groq ({model_id})",
                )
                final_witness = message
                if language == "en":
                    final_witness = parsed.get("translated_witness_statement") or translate_to_english_if_needed(message, "en")
                return reply, attrs, regs, prov, final_witness
            except Exception as exc:
                logger.warning("Groq model %s failed (%s), trying next...", model_id, exc)

    # Stage 2: Try Local Ollama (llama3.2:3b)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "messages": messages_payload,
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.2},
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                raw_content = data.get("message", {}).get("content", "{}")
                parsed = _extract_json_block(raw_content)
                reply, attrs, regs, prov = _sanitize_llm_output(
                    parsed,
                    current_attributes,
                    has_existing_sketch,
                    forced_target_region,
                    provider=f"Ollama Local ({settings.OLLAMA_MODEL})",
                )
                final_witness = message
                if language == "en":
                    final_witness = parsed.get("translated_witness_statement") or translate_to_english_if_needed(message, "en")
                return reply, attrs, regs, prov, final_witness
    except Exception as exc:
        logger.info("Local Ollama not reachable (%s), using deterministic Forensic NLP Engine.", exc)

    # Stage 3: Deterministic Forensic NLP Fallback
    final_witness = translate_to_english_if_needed(message, "en") if language == "en" else message
    reply, updated, regions = _rule_based_fallback_parser(
        message=final_witness,
        current_attributes=current_attributes,
        has_existing_sketch=has_existing_sketch,
        forced_region=forced_target_region,
    )
    return reply, updated, regions, "Forensic NLP Engine (Offline Fallback)", final_witness


def _sanitize_llm_output(
    parsed: Dict[str, Any],
    current_attributes: Dict[str, str],
    has_existing_sketch: bool,
    forced_target_region: Optional[str],
    provider: str,
) -> Tuple[str, Dict[str, str], List[str], str]:
    merged_attrs = dict(DEFAULT_FACIAL_STATE)
    merged_attrs.update(current_attributes or {})
    llm_attrs = parsed.get("updated_attributes") or {}
    if isinstance(llm_attrs, dict):
        for k in DEFAULT_FACIAL_STATE.keys():
            val = llm_attrs.get(k)
            if isinstance(val, str) and val.strip():
                merged_attrs[k] = val.strip()

    raw_regions = parsed.get("target_regions") or []
    if isinstance(raw_regions, str):
        raw_regions = [raw_regions]
    regions = [r.strip().lower() for r in raw_regions if isinstance(r, str) and r.strip().lower() in VALID_REGIONS]

    if forced_target_region and forced_target_region in VALID_REGIONS and forced_target_region != "none":
        regions = [forced_target_region]
    elif not has_existing_sketch:
        regions = ["full_face"]
    elif not regions:
        regions = ["full_face"]

    reply = parsed.get("interviewer_reply")
    if not isinstance(reply, str) or not reply.strip():
        reply = (
            "I have updated the composite attributes for the "
            + ", ".join(regions)
            + ". Please review the updated sketch and let me know what needs further adjustment."
        )

    return reply.strip(), merged_attrs, regions, provider


def transcribe_witness_audio(audio_bytes: bytes, filename: str = "witness.webm", language: str = "en") -> Dict[str, str]:
    """
    Transcribes spoken witness descriptions into text using Groq Whisper (`whisper-large-v3-turbo`).
    If requested language is English ('en'), translates any foreign spoken language (e.g. Telugu, Hindi) directly into natural English text!
    """
    if settings.GROQ_API_KEY and settings.GROQ_API_KEY != "your_groq_api_key_here":
        try:
            from groq import Groq

            client = Groq(api_key=settings.GROQ_API_KEY)
            lang_iso = language.split("-")[0].lower() if language else "en"

            text = ""
            if lang_iso == "en":
                # Translate any regional language audio (Telugu, Hindi, Kannada, Tamil, etc.) directly into English!
                try:
                    translation = client.audio.translations.create(
                        file=(filename, audio_bytes),
                        model="whisper-large-v3-turbo",
                        prompt="Forensic police composite witness interview in English. Facial features, age, gender, hair, eyes, nose, mouth.",
                        response_format="json",
                    )
                    text = getattr(translation, "text", "") or ""
                except Exception as t_err:
                    logger.warning("Whisper translation failed (%s), trying transcription...", t_err)

            if not text:
                transcription = client.audio.transcriptions.create(
                    file=(filename, audio_bytes),
                    model="whisper-large-v3-turbo",
                    language=lang_iso if lang_iso in ("en", "hi", "kn", "te", "ta", "es", "fr") else None,
                    response_format="json",
                )
                text = getattr(transcription, "text", "") or ""

            # Extra guarantee: If English is selected, ensure no Indic/Telugu script remains in the text!
            if lang_iso == "en":
                text = translate_to_english_if_needed(text, "en")

            return {
                "text": text.strip(),
                "provider": "Groq Whisper (whisper-large-v3-turbo)",
                "language": lang_iso,
            }
        except Exception as exc:
            logger.warning("Groq Whisper transcription failed (%s)", exc)
            raise RuntimeError(f"Groq Whisper transcription error: {exc}") from exc
    raise RuntimeError("GROQ_API_KEY not configured for server-side Whisper transcription.")


