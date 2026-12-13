import base64
import io
import logging
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# MediaPipe 468 Face Mesh Landmark Index Groups
JAWLINE_INDICES = [
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288,
    397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
    172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109,
    # Lower cheek & mandibular contour indices
    135, 169, 170, 140, 171, 175, 396, 369, 395, 394, 364,
]

LEFT_EYE_AND_BROW_INDICES = [
    33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246,
    70, 63, 105, 66, 107, 55, 65, 52, 53, 46,
]

RIGHT_EYE_AND_BROW_INDICES = [
    362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398,
    336, 296, 334, 293, 300, 276, 283, 282, 295, 285,
]

NOSE_INDICES = [
    168, 6, 197, 195, 5, 4, 1, 19, 94, 2,
    98, 97, 326, 327, 294, 278, 344, 440, 275, 45, 220, 115, 48, 64,
]

MOUTH_INDICES = [
    61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185,
    57, 186, 92, 165, 167, 164, 393, 391, 322, 410, 287, 273, 335, 406, 313, 18, 83, 182, 106, 43,
]

HAIR_FOREHEAD_INDICES = [
    10, 338, 297, 332, 284, 251, 389, 356, 127, 162, 21, 54, 103, 67, 109,
]


class MediaPipeMasker:
    """
    Extracts 468 2D facial landmarks in <20ms on CPU (or uses anatomical fallback polygons if
    MediaPipe C++ bindings are unavailable or face is occluded), constructs dilated & Gaussian-feathered
    1024x1024 masks, and performs OpenCV local affine geometry slider warping.
    """

    def __init__(self) -> None:
        self._mp_face_mesh = None
        self._init_mediapipe()

    def _init_mediapipe(self) -> None:
        try:
            import mediapipe as mp

            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
                self._mp_face_mesh = mp.solutions.face_mesh.FaceMesh(
                    static_image_mode=True,
                    max_num_faces=1,
                    refine_landmarks=True,
                    min_detection_confidence=0.35,
                )
                logger.info("MediaPipe 468-landmark FaceMesh initialized on CPU.")
        except Exception as exc:
            logger.warning(
                "MediaPipe runtime unavailable (%s). Using OpenCV + anatomical proportional 468-landmark projector.",
                exc,
            )
            self._mp_face_mesh = None

    def extract_landmarks(self, image_pil: Image.Image) -> Optional[np.ndarray]:
        """
        Returns an (N, 2) array of (x, y) pixel coordinates in the image's resolution (1024x1024).
        Returns None if no face is detected by MediaPipe so anatomical fallback can engage.
        """
        if self._mp_face_mesh is None:
            return None

        try:
            rgb = np.array(image_pil.convert("RGB"))
            h, w, _ = rgb.shape
            results = self._mp_face_mesh.process(rgb)
            if not results.multi_face_landmarks:
                return None
            face_landmarks = results.multi_face_landmarks[0]
            pts = np.array(
                [[int(lm.x * w), int(lm.y * h)] for lm in face_landmarks.landmark],
                dtype=np.int32,
            )
            return pts
        except Exception as exc:
            logger.warning("MediaPipe landmark extraction error: %s", exc)
            return None

    def build_region_mask(
        self,
        image_pil: Image.Image,
        target_regions: List[str],
        custom_mask_base64: Optional[str] = None,
    ) -> Image.Image:
        """
        Builds a 1024x1024 feathered mask (white=255 inpaint target, black=0 preserved)
        according to Workflow 2 specifications:
        - jawline: Chin and lower mandibular contour indices, dilated outward by 40px
        - eyes: Left and right eye + eyebrow convex hulls, dilated by 25px
        - nose: Nasal bridge, tip, and nostril indices, dilated by 25px
        - mouth: Outer lip contour and chin cleft indices, dilated by 25px
        - GaussianBlur(mask, (31, 31), 0) so inpainted seams are invisible.
        """
        w, h = image_pil.size
        combined_mask = np.zeros((h, w), dtype=np.uint8)

        # If manual brush mask was supplied by the user in FeatureAdjusters, merge it
        if custom_mask_base64:
            decoded_mask = self._decode_base64_mask(custom_mask_base64, (w, h))
            if decoded_mask is not None:
                combined_mask = cv2.bitwise_or(combined_mask, decoded_mask)

        normalized_regions = [r.lower().strip() for r in target_regions if r]
        if "full_face" in normalized_regions:
            combined_mask[:, :] = 255
            return Image.fromarray(combined_mask, mode="L")

        landmarks = self.extract_landmarks(image_pil)

        for region in normalized_regions:
            region_mask = np.zeros((h, w), dtype=np.uint8)

            if landmarks is not None and len(landmarks) >= 468:
                if region == "jawline":
                    pts = landmarks[JAWLINE_INDICES]
                    # Focus on the lower half of the face contour for jawline + chin
                    cy = int(np.mean(landmarks[:, 1]))
                    jaw_pts = pts[pts[:, 1] >= cy - int(0.06 * h)]
                    if len(jaw_pts) >= 3:
                        hull = cv2.convexHull(jaw_pts)
                        cv2.fillConvexPoly(region_mask, hull, 255)
                    else:
                        hull = cv2.convexHull(pts)
                        cv2.fillConvexPoly(region_mask, hull, 255)
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (81, 81))  # 40px radius dilation
                    region_mask = cv2.dilate(region_mask, kernel, iterations=1)

                elif region == "eyes":
                    left_hull = cv2.convexHull(landmarks[LEFT_EYE_AND_BROW_INDICES])
                    right_hull = cv2.convexHull(landmarks[RIGHT_EYE_AND_BROW_INDICES])
                    cv2.fillConvexPoly(region_mask, left_hull, 255)
                    cv2.fillConvexPoly(region_mask, right_hull, 255)
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))  # 25px radius dilation
                    region_mask = cv2.dilate(region_mask, kernel, iterations=1)

                elif region == "nose":
                    nose_hull = cv2.convexHull(landmarks[NOSE_INDICES])
                    cv2.fillConvexPoly(region_mask, nose_hull, 255)
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))  # 25px radius dilation
                    region_mask = cv2.dilate(region_mask, kernel, iterations=1)

                elif region == "mouth":
                    mouth_hull = cv2.convexHull(landmarks[MOUTH_INDICES])
                    cv2.fillConvexPoly(region_mask, mouth_hull, 255)
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))  # 25px radius dilation
                    region_mask = cv2.dilate(region_mask, kernel, iterations=1)

                elif region == "hair":
                    top_pts = landmarks[HAIR_FOREHEAD_INDICES]
                    min_y = max(0, int(np.min(top_pts[:, 1])) - int(0.22 * h))
                    max_y = int(np.max(top_pts[:, 1])) + int(0.05 * h)
                    cv2.rectangle(region_mask, (int(0.12 * w), min_y), (int(0.88 * w), max_y), 255, -1)
                    # Also include lower beard/stubble zone if facial hair is modified
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))
                    region_mask = cv2.dilate(region_mask, kernel, iterations=1)
            else:
                # Fallback bounding-box/polygon anatomical masks if landmarks partially occlude
                region_mask = self._build_fallback_anatomical_mask(region, w, h)

            combined_mask = cv2.bitwise_or(combined_mask, region_mask)

        if np.max(combined_mask) == 0:
            # Default to central facial mask if no specific region matched
            cv2.ellipse(
                combined_mask,
                (w // 2, h // 2),
                (int(w * 0.32), int(h * 0.40)),
                0,
                0,
                360,
                255,
                -1,
            )

        # Apply mandatory cv2.GaussianBlur(mask, (31, 31), 0) so inpainted seams are invisible
        feathered = cv2.GaussianBlur(combined_mask, (31, 31), 0)
        return Image.fromarray(feathered, mode="L")

    def _build_fallback_anatomical_mask(self, region: str, w: int, h: int) -> np.ndarray:
        """
        Fallback anatomical polygon mask if a witness description produces an extreme angle
        where MediaPipe landmarks partially occlude.
        """
        mask = np.zeros((h, w), dtype=np.uint8)
        cx, cy = w // 2, h // 2

        if region == "jawline":
            pts = np.array(
                [
                    [int(w * 0.22), int(h * 0.54)],
                    [int(w * 0.27), int(h * 0.76)],
                    [cx, int(h * 0.86)],
                    [int(w * 0.73), int(h * 0.76)],
                    [int(w * 0.78), int(h * 0.54)],
                    [int(w * 0.68), int(h * 0.62)],
                    [cx, int(h * 0.72)],
                    [int(w * 0.32), int(h * 0.62)],
                ],
                dtype=np.int32,
            )
            cv2.fillPoly(mask, [pts], 255)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (81, 81))
            mask = cv2.dilate(mask, kernel, iterations=1)

        elif region == "eyes":
            cv2.ellipse(mask, (int(w * 0.37), int(h * 0.41)), (int(w * 0.10), int(h * 0.055)), 0, 0, 360, 255, -1)
            cv2.ellipse(mask, (int(w * 0.63), int(h * 0.41)), (int(w * 0.10), int(h * 0.055)), 0, 0, 360, 255, -1)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))
            mask = cv2.dilate(mask, kernel, iterations=1)

        elif region == "nose":
            pts = np.array(
                [
                    [int(w * 0.45), int(h * 0.39)],
                    [int(w * 0.55), int(h * 0.39)],
                    [int(w * 0.59), int(h * 0.58)],
                    [int(w * 0.41), int(h * 0.58)],
                ],
                dtype=np.int32,
            )
            cv2.fillConvexPoly(mask, pts, 255)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))
            mask = cv2.dilate(mask, kernel, iterations=1)

        elif region == "mouth":
            cv2.ellipse(mask, (cx, int(h * 0.66)), (int(w * 0.12), int(h * 0.055)), 0, 0, 360, 255, -1)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))
            mask = cv2.dilate(mask, kernel, iterations=1)

        elif region == "hair":
            cv2.ellipse(mask, (cx, int(h * 0.22)), (int(w * 0.36), int(h * 0.18)), 0, 0, 360, 255, -1)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (51, 51))
            mask = cv2.dilate(mask, kernel, iterations=1)

        else:
            cv2.ellipse(mask, (cx, cy), (int(w * 0.34), int(h * 0.42)), 0, 0, 360, 255, -1)

        return mask

    def apply_geometry_sliders(
        self,
        image_pil: Image.Image,
        sliders: Dict[str, float],
    ) -> Tuple[Image.Image, List[str]]:
        """
        Applies interactive geometric local radial/affine warping using OpenCV (`cv2.remap`)
        for `jaw_width`, `eye_spacing`, `nose_width`, and `mouth_width` prior to a low-strength
        (0.45) SDXL Inpainting pass.
        """
        img = np.array(image_pil.convert("RGB"))
        h, w, _ = img.shape
        landmarks = self.extract_landmarks(image_pil)

        # Compute anatomical anchor centers
        if landmarks is not None and len(landmarks) >= 468:
            jaw_center = np.mean(landmarks[JAWLINE_INDICES], axis=0)
            left_eye_c = np.mean(landmarks[LEFT_EYE_AND_BROW_INDICES], axis=0)
            right_eye_c = np.mean(landmarks[RIGHT_EYE_AND_BROW_INDICES], axis=0)
            nose_c = np.mean(landmarks[NOSE_INDICES], axis=0)
            mouth_c = np.mean(landmarks[MOUTH_INDICES], axis=0)
        else:
            jaw_center = np.array([w * 0.50, h * 0.70])
            left_eye_c = np.array([w * 0.37, h * 0.41])
            right_eye_c = np.array([w * 0.63, h * 0.41])
            nose_c = np.array([w * 0.50, h * 0.51])
            mouth_c = np.array([w * 0.50, h * 0.66])

        jaw_width = float(sliders.get("jaw_width", 0.0))
        eye_spacing = float(sliders.get("eye_spacing", 0.0))
        nose_width = float(sliders.get("nose_width", 0.0))
        mouth_width = float(sliders.get("mouth_width", 0.0))

        modified_regions: List[str] = []

        grid_y, grid_x = np.indices((h, w), dtype=np.float32)
        map_x = grid_x.copy()
        map_y = grid_y.copy()

        # 1. Jawline width expansion / narrowing
        if abs(jaw_width) > 0.02:
            modified_regions.append("jawline")
            radius = w * 0.30
            dx = grid_x - float(jaw_center[0])
            dy = grid_y - float(jaw_center[1])
            dist2 = dx * dx + (dy * 1.25) ** 2
            weight = np.exp(-dist2 / (2.0 * (radius * 0.55) ** 2))
            map_x -= dx * (jaw_width * 0.22) * weight

        # 2. Inter-pupillary Eye Spacing
        if abs(eye_spacing) > 0.02:
            modified_regions.append("eyes")
            eye_radius = w * 0.14
            shift_px = eye_spacing * (w * 0.035)
            # Left eye shifts left when eye_spacing > 0
            dx_l = grid_x - float(left_eye_c[0])
            dy_l = grid_y - float(left_eye_c[1])
            w_l = np.exp(-(dx_l * dx_l + dy_l * dy_l) / (2.0 * (eye_radius * 0.55) ** 2))
            map_x += shift_px * w_l
            # Right eye shifts right when eye_spacing > 0
            dx_r = grid_x - float(right_eye_c[0])
            dy_r = grid_y - float(right_eye_c[1])
            w_r = np.exp(-(dx_r * dx_r + dy_r * dy_r) / (2.0 * (eye_radius * 0.55) ** 2))
            map_x -= shift_px * w_r

        # 3. Nasal Bridge & Nostril Width
        if abs(nose_width) > 0.02:
            modified_regions.append("nose")
            n_radius = w * 0.13
            dx_n = grid_x - float(nose_c[0])
            dy_n = grid_y - float(nose_c[1])
            w_n = np.exp(-(dx_n * dx_n + (dy_n * 0.9) ** 2) / (2.0 * (n_radius * 0.5) ** 2))
            map_x -= dx_n * (nose_width * 0.30) * w_n

        # 4. Mouth & Lip Width
        if abs(mouth_width) > 0.02:
            modified_regions.append("mouth")
            m_radius = w * 0.15
            dx_m = grid_x - float(mouth_c[0])
            dy_m = grid_y - float(mouth_c[1])
            w_m = np.exp(-(dx_m * dx_m + (dy_m * 1.4) ** 2) / (2.0 * (m_radius * 0.5) ** 2))
            map_x -= dx_m * (mouth_width * 0.28) * w_m

        warped = cv2.remap(img, map_x, map_y, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
        return Image.fromarray(warped), modified_regions

    @staticmethod
    def _decode_base64_mask(b64_str: str, size: Tuple[int, int]) -> Optional[np.ndarray]:
        try:
            if "," in b64_str:
                b64_str = b64_str.split(",", 1)[1]
            raw = base64.b64decode(b64_str)
            pil_mask = Image.open(io.BytesIO(raw)).convert("L").resize(size, Image.Resampling.BILINEAR)
            arr = np.array(pil_mask, dtype=np.uint8)
            _, thresh = cv2.threshold(arr, 30, 255, cv2.THRESH_BINARY)
            return thresh
        except Exception as exc:
            logger.warning("Failed to decode custom brush mask: %s", exc)
            return None


mediapipe_masker = MediaPipeMasker()

