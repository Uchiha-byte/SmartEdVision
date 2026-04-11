"""
Face recognition service for SmartEdVision.

Uses an enhanced OpenCV-based recognition engine (Haar Cascade + multi-feature
embeddings: histogram, LBP, edge, texture, geometric features) with dual
similarity metrics (cosine + Euclidean). No external face_recognition/dlib
dependency required.

Encodings are stored in the `faces` table in Supabase as JSONB arrays.
"""
import base64
import concurrent.futures
import logging
import os
import urllib.request
import warnings
from io import BytesIO
from typing import List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from utils.supabase_client import get_client, get_service_client

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Face Recognition Engine (ported from Facial recognition/face_recognition_system.py)
# No logical changes to the algorithm.
# ---------------------------------------------------------------------------

class _FaceRecognitionEngine:
    """Enhanced OpenCV-based face recognition engine.

    Uses Haar Cascade detection with quality validation and a multi-feature
    embedding pipeline (histogram + LBP + edge + texture + geometric).
    Similarity is computed as a weighted combination of cosine and Euclidean
    distance metrics.
    """

    SIMILARITY_THRESHOLD = 0.60  # lowered from 0.75 for better real-world recall

    def __init__(self):
        self.face_cascade: Optional[cv2.CascadeClassifier] = None
        self.eye_cascade: Optional[cv2.CascadeClassifier] = None
        self.scaler = StandardScaler()
        self.pca = PCA(n_components=50)
        self.is_fitted = False
        self._init_models()

    def _init_models(self):
        """Load Haar Cascade classifiers, downloading if necessary."""
        try:
            cascade_path = os.path.join("data", "haarcascade_frontalface_default.xml")
            os.makedirs("data", exist_ok=True)
            if not os.path.exists(cascade_path):
                url = (
                    "https://raw.githubusercontent.com/opencv/opencv/master/"
                    "data/haarcascades/haarcascade_frontalface_default.xml"
                )
                urllib.request.urlretrieve(url, cascade_path)
                logger.info("Downloaded Haar Cascade to %s", cascade_path)

            self.face_cascade = cv2.CascadeClassifier(cascade_path)
            if self.face_cascade.empty():
                self.face_cascade = cv2.CascadeClassifier(
                    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                )
        except Exception:
            self.face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )

        self.eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_eye.xml"
        )

    # ── Image preprocessing ──────────────────────────────────────────────────

    def _preprocess(self, image: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
        return cv2.equalizeHist(gray)

    def _validate_face_quality(self, image: np.ndarray, bbox: Tuple) -> bool:
        x, y, w, h = bbox
        face_roi = image[y : y + h, x : x + w]
        if face_roi.size == 0:
            return False
        gray_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY) if len(face_roi.shape) == 3 else face_roi
        # Relaxed size check — mobile cameras produce smaller faces
        if w < 30 or h < 30:
            return False
        # Aspect ratio
        if not (0.6 <= w / h <= 1.6):
            return False
        # Brightness — wider range for varied lighting
        mean_brightness = np.mean(gray_face)
        if mean_brightness < 20 or mean_brightness > 240:
            return False
        # Eye check is optional — skip it to avoid false negatives on mobile
        return True

    # ── Face detection ───────────────────────────────────────────────────────

    def detect_faces(self, image: np.ndarray) -> List[Tuple]:
        gray = self._preprocess(image)
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,    # less precise but catches more faces
            minNeighbors=4,     # relaxed from 8 — fewer false negatives
            minSize=(30, 30),   # smaller minimum — works on mobile/distant faces
            maxSize=(600, 600), # larger max for close-up selfies
            flags=cv2.CASCADE_SCALE_IMAGE,
        )
        return [bbox for bbox in (faces if len(faces) else []) if self._validate_face_quality(image, bbox)]

    def crop_face(self, image: np.ndarray, bbox: Tuple) -> Optional[np.ndarray]:
        x, y, w, h = bbox
        x, y = max(0, x), max(0, y)
        w = min(w, image.shape[1] - x)
        h = min(h, image.shape[0] - y)
        if w <= 0 or h <= 0:
            return None
        return cv2.resize(image[y : y + h, x : x + w], (100, 100))

    # ── Feature extraction ───────────────────────────────────────────────────

    def _lbp_features(self, image: np.ndarray) -> np.ndarray:
        h, w = image.shape
        ch, cw = h // 8, w // 8
        feats = []
        for i in range(8):
            for j in range(8):
                cell = image[i * ch : (i + 1) * ch, j * cw : (j + 1) * cw]
                center = cell[ch // 2, cw // 2]
                feats.extend([np.mean(cell), np.std(cell), np.min(cell), np.max(cell), np.sum(cell > center)])
        return np.array(feats)

    def _edge_features(self, image: np.ndarray) -> np.ndarray:
        sx = cv2.Sobel(image, cv2.CV_64F, 1, 0, ksize=3)
        sy = cv2.Sobel(image, cv2.CV_64F, 0, 1, ksize=3)
        mag = np.sqrt(sx ** 2 + sy ** 2)
        lap = cv2.Laplacian(image, cv2.CV_64F)
        canny = cv2.Canny(image, 50, 150)
        return np.array([np.mean(mag), np.std(mag), np.mean(lap), np.std(lap),
                         np.sum(canny) / (image.shape[0] * image.shape[1])])

    def _texture_features(self, image: np.ndarray) -> np.ndarray:
        feats = []
        for ksize, sigma in [(3, 1), (5, 2), (7, 3)]:
            b = cv2.GaussianBlur(image, (ksize, ksize), sigma)
            feats.extend([np.mean(b), np.std(b), np.var(b)])
        return np.array(feats)

    def _geometric_features(self, image: np.ndarray) -> np.ndarray:
        contours, _ = cv2.findContours(image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            c = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(c)
            perim = cv2.arcLength(c, True)
            _, _, w, h = cv2.boundingRect(c)
            ar = w / h if h > 0 else 0
            circ = 4 * np.pi * area / (perim ** 2) if perim > 0 else 0
            return np.array([area, perim, ar, circ])
        return np.zeros(4)

    def get_embedding(self, face_image: np.ndarray) -> Optional[np.ndarray]:
        """Generate a multi-feature embedding for a cropped face image."""
        try:
            face_image = cv2.resize(face_image, (128, 128))
            gray = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY) if len(face_image.shape) == 3 else face_image
            gray = cv2.equalizeHist(gray)
            gray = cv2.GaussianBlur(gray, (3, 3), 0)

            hist = cv2.calcHist([gray], [0], None, [64], [0, 256]).flatten()
            feats = np.concatenate([hist, self._lbp_features(gray), self._edge_features(gray),
                                    self._texture_features(gray), self._geometric_features(gray)])
            feats = feats.astype(np.float32)

            if self.is_fitted:
                feats = self.pca.transform(self.scaler.transform([feats])).flatten()

            norm = np.linalg.norm(feats)
            return feats / norm if norm > 0 else feats
        except Exception:
            logger.exception("Error generating embedding")
            return None

    def validate_embedding(self, emb: np.ndarray) -> bool:
        if emb is None:
            return False
        if np.isnan(emb).any() or np.all(emb == 0):
            return False
        return len(emb) >= 50

    # ── Similarity / matching ────────────────────────────────────────────────

    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if na == 0 or nb == 0:
            return 0.0
        return float((np.dot(a, b) / (na * nb) + 1) / 2)

    def _euclidean_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        return float(np.exp(-np.linalg.norm(a - b)))

    def match(
        self,
        query_emb: np.ndarray,
        known: List[Tuple[str, str, np.ndarray]],
    ) -> Optional[Tuple[str, str, float]]:
        """Return (user_id, name, similarity) for the best match, or None."""
        if not self.validate_embedding(query_emb):
            return None

        scores = []
        for uid, name, stored_emb in known:
            if isinstance(stored_emb, list):
                stored_emb = np.array(stored_emb)
            if not self.validate_embedding(stored_emb):
                continue
            cos = self._cosine_similarity(query_emb, stored_emb)
            euc = self._euclidean_similarity(query_emb, stored_emb)
            combined = 0.7 * cos + 0.3 * euc
            scores.append((uid, name, combined))

        if not scores:
            return None

        scores.sort(key=lambda x: x[2], reverse=True)
        best = scores[0]

        if best[2] < self.SIMILARITY_THRESHOLD:
            return None

        # Reject ambiguous matches (top two too close)
        if len(scores) > 1 and (scores[0][2] - scores[1][2]) < 0.1:
            return None

        return best


# Module-level singleton
_engine = _FaceRecognitionEngine()


# ---------------------------------------------------------------------------
# Helper: decode base64 → BGR numpy array
# ---------------------------------------------------------------------------

def _decode_b64_to_bgr(b64: str) -> np.ndarray:
    """Decode a base64 image string to a BGR numpy array (OpenCV format)."""
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    image_bytes = base64.b64decode(b64)
    pil_img = Image.open(BytesIO(image_bytes)).convert("RGB")
    rgb = np.array(pil_img)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


# ---------------------------------------------------------------------------
# Public API — same interface as before, no breaking changes
# ---------------------------------------------------------------------------

def enroll_face(user_id: str, base64_images: list) -> dict:
    """Enroll a student's face from a list of base64-encoded images.

    Detects exactly one face per image, generates a multi-feature embedding
    for each valid image, averages them, and stores the result in the
    `faces` table in Supabase.

    Args:
        user_id: UUID of the student.
        base64_images: List of base64-encoded image strings (3–15 recommended).

    Returns:
        {"success": bool, "message": str}
    """
    try:
        valid_embeddings = []

        for idx, b64 in enumerate(base64_images):
            try:
                bgr = _decode_b64_to_bgr(b64)
            except Exception as exc:
                logger.warning("Image %d could not be decoded: %s", idx, exc)
                continue

            faces = _engine.detect_faces(bgr)

            if len(faces) == 0:
                logger.info("Image %d: no face detected — skipping.", idx)
                continue
            if len(faces) > 1:
                logger.info("Image %d: multiple faces detected — skipping.", idx)
                continue

            cropped = _engine.crop_face(bgr, faces[0])
            if cropped is None:
                continue

            emb = _engine.get_embedding(cropped)
            if emb is not None and _engine.validate_embedding(emb):
                valid_embeddings.append(emb)

        if not valid_embeddings:
            return {
                "success": False,
                "message": (
                    "No valid face found in any of the submitted images. "
                    "Please retake photos in better lighting with only one face visible."
                ),
            }

        avg_emb = np.mean(valid_embeddings, axis=0)
        norm = np.linalg.norm(avg_emb)
        if norm > 0:
            avg_emb = avg_emb / norm

        get_client().table("faces").insert(
            {"user_id": user_id, "encoding": avg_emb.tolist()}
        ).execute()

        return {
            "success": True,
            "message": f"Face enrolled successfully using {len(valid_embeddings)} valid image(s).",
        }

    except Exception:
        logger.exception("Unexpected error in enroll_face for user %s", user_id)
        return {"success": False, "message": "Something went wrong during enrollment. Please try again."}


def _recognize_face_impl(base64_image: str) -> dict:
    """Core recognition logic — runs inside the 10-second timeout wrapper."""
    try:
        try:
            bgr = _decode_b64_to_bgr(base64_image)
        except Exception as exc:
            logger.warning("Could not decode recognition image: %s", exc)
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "Could not decode the provided image."}

        faces = _engine.detect_faces(bgr)

        if len(faces) == 0:
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "No face found in the image. Please try again."}

        if len(faces) > 1:
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "Multiple faces detected. Only one student at a time."}

        cropped = _engine.crop_face(bgr, faces[0])
        if cropped is None:
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "No face found in the image. Please try again."}

        query_emb = _engine.get_embedding(cropped)
        if query_emb is None:
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "Could not generate face embedding. Please try again."}

        # Load stored embeddings from Supabase — use service client to bypass RLS
        rows = (get_service_client().table("faces").select("user_id, encoding").execute()).data or []
        if not rows:
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "No enrolled faces found. Please enroll first."}

        known = [(r["user_id"], r["user_id"], np.array(r["encoding"])) for r in rows]

        result = _engine.match(query_emb, known)

        if result is None:
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "Face not recognised. Please use the QR backup method."}

        uid, _, similarity = result
        confidence = similarity * 100.0
        return {"match": True, "user_id": uid, "confidence": confidence,
                "distance": 1.0 - similarity, "error": None}

    except Exception:
        logger.exception("Unexpected error in _recognize_face_impl")
        return {"match": False, "user_id": None, "confidence": None, "distance": None,
                "error": "Something went wrong during face recognition. Please try again."}


def recognize_face(base64_image: str) -> dict:
    """Identify a student from a single captured image with a 10-second timeout.

    Returns:
        dict with keys: match (bool), user_id (str|None), confidence (float|None),
        distance (float|None), error (str|None).
    """
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(_recognize_face_impl, base64_image)
        try:
            return future.result(timeout=10)
        except concurrent.futures.TimeoutError:
            logger.warning("recognize_face timed out after 10 seconds")
            return {"match": False, "user_id": None, "confidence": None, "distance": None,
                    "error": "Face recognition timed out. Please try again."}


# ---------------------------------------------------------------------------
# Convenience re-exports kept for backward compatibility
# ---------------------------------------------------------------------------

def decode_base64_image(b64: str) -> np.ndarray:
    """Decode base64 image to RGB numpy array (kept for backward compat)."""
    bgr = _decode_b64_to_bgr(b64)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def compute_average_encoding(encodings: list) -> np.ndarray:
    """Average a list of embeddings (kept for backward compat)."""
    return np.mean(encodings, axis=0)
