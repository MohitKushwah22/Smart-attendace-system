"""
Face recognition service — handles capture, training, and real-time recognition.
Optimized for speed with threaded camera, cached encodings, HOG model, and frame skipping.
"""
import cv2
import os
import pickle
import numpy as np
import time
import logging
import threading
from flask import current_app

logger = logging.getLogger(__name__)

try:
    import face_recognition
except ImportError:
    face_recognition = None
    logger.warning('face_recognition library not available. Recognition features disabled.')

# ──────────────────────────────────────────────────────────────
#  PERFORMANCE: Threaded Camera Reader
#  Reads frames in a background thread so the main loop never
#  blocks waiting for cv2.VideoCapture.read()
# ──────────────────────────────────────────────────────────────

class ThreadedCamera:
    """Non-blocking camera reader using a background thread."""

    def __init__(self, src=0):
        self.cap = cv2.VideoCapture(src, cv2.CAP_DSHOW)  # DirectShow = faster on Windows
        # HD resolution for classroom range — detects faces at 5-8 meters
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimal buffer = less latency
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        self.grabbed = False
        self.frame = None
        self.running = True
        self.lock = threading.Lock()

        # Start background reader
        self.thread = threading.Thread(target=self._update, daemon=True)
        self.thread.start()

        # Wait for first frame (warm-up)
        deadline = time.time() + 3.0
        while self.frame is None and time.time() < deadline:
            time.sleep(0.05)

    def _update(self):
        """Continuously grab frames in background."""
        while self.running:
            grabbed, frame = self.cap.read()
            with self.lock:
                self.grabbed = grabbed
                self.frame = frame

    def read(self):
        """Return the latest frame (non-blocking)."""
        with self.lock:
            return self.grabbed, self.frame.copy() if self.frame is not None else None

    def release(self):
        """Stop the reader thread and release the camera."""
        self.running = False
        self.thread.join(timeout=2)
        self.cap.release()


# ──────────────────────────────────────────────────────────────
#  PERFORMANCE: In-memory encoding cache
# ──────────────────────────────────────────────────────────────

_encoding_cache = None
_encoding_cache_time = 0


def _load_encodings_cached():
    """Load face encodings with in-memory caching (reload every 60s max)."""
    global _encoding_cache, _encoding_cache_time

    now = time.time()
    if _encoding_cache is not None and (now - _encoding_cache_time) < 60:
        return _encoding_cache

    try:
        encodings_dir = current_app.config['ENCODINGS_FOLDER']
    except RuntimeError:
        encodings_dir = 'encodings'

    pickle_path = os.path.join(encodings_dir, "encodings.pickle")
    try:
        with open(pickle_path, "rb") as f:
            _encoding_cache = pickle.load(f)
            _encoding_cache_time = now
            logger.info(f'Encodings loaded: {len(_encoding_cache.get("encodings", []))} faces')
    except FileNotFoundError:
        _encoding_cache = {"encodings": [], "names": [], "rolls": []}
        _encoding_cache_time = now

    return _encoding_cache


def invalidate_encoding_cache():
    """Force reload of encodings on next access (call after training)."""
    global _encoding_cache, _encoding_cache_time
    _encoding_cache = None
    _encoding_cache_time = 0


# ──────────────────────────────────────────────────────────────
#  Anti-proxy tracking
# ──────────────────────────────────────────────────────────────

recent_detections = {}


# ──────────────────────────────────────────────────────────────
#  Face Capture (unchanged — runs locally with GUI)
# ──────────────────────────────────────────────────────────────

def capture_faces(name, roll_number, department, max_images=None):
    """
    Capture face images from webcam and save to dataset folder.
    Uses Haar cascade for face detection during capture.
    """
    if max_images is None:
        try:
            max_images = current_app.config['FACE_CAPTURE_COUNT']
        except RuntimeError:
            max_images = 20

    try:
        dataset_folder = current_app.config['DATASET_FOLDER']
    except RuntimeError:
        dataset_folder = 'dataset'

    folder = os.path.join(dataset_folder, f"{name}_{roll_number}")
    os.makedirs(folder, exist_ok=True)

    cap = cv2.VideoCapture(0)
    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
    )
    count = 0

    while count < max_images:
        ret, frame = cap.read()
        if not ret:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, 1.3, 5)

        for (x, y, w, h) in faces:
            count += 1
            cv2.imwrite(f"{folder}/{count}.jpg", frame[y:y+h, x:x+w])

        # Small delay to ensure varied frames and prevent CPU hogging
        time.sleep(0.1)

    cap.release()
    logger.info(f'Captured {count} face images for {name} ({roll_number})')
    return count


# ──────────────────────────────────────────────────────────────
#  Training (with cache invalidation)
# ──────────────────────────────────────────────────────────────

def train_all():
    """
    Encode all face images in the dataset folder and save as pickle.
    Returns status message.
    """
    if not face_recognition:
        return "face_recognition library not available."

    try:
        dataset_dir = current_app.config['DATASET_FOLDER']
        encodings_dir = current_app.config['ENCODINGS_FOLDER']
    except RuntimeError:
        dataset_dir = 'dataset'
        encodings_dir = 'encodings'

    os.makedirs(encodings_dir, exist_ok=True)

    known_encodings = []
    known_names = []
    known_rolls = []

    if not os.path.exists(dataset_dir):
        return "No dataset directory found."

    for folder in os.listdir(dataset_dir):
        if "_" not in folder:
            continue
        name, roll = folder.split('_', 1)
        folder_path = os.path.join(dataset_dir, folder)
        if not os.path.isdir(folder_path):
            continue

        for file in os.listdir(folder_path):
            img_path = os.path.join(folder_path, file)
            try:
                img = face_recognition.load_image_file(img_path)
                encodings = face_recognition.face_encodings(img)
                if encodings:
                    known_encodings.append(encodings[0])
                    known_names.append(name)
                    known_rolls.append(roll)
            except Exception as e:
                logger.warning(f'Error encoding {img_path}: {e}')

    pickle_path = os.path.join(encodings_dir, "encodings.pickle")
    with open(pickle_path, "wb") as f:
        pickle.dump({
            "encodings": known_encodings,
            "names": known_names,
            "rolls": known_rolls
        }, f)

    # Invalidate the in-memory cache so next stream uses new encodings
    invalidate_encoding_cache()

    logger.info(f'Training complete: {len(known_encodings)} face encodings saved.')
    return f"Training completed. {len(known_encodings)} encodings saved."


# ──────────────────────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────────────────────

def _calculate_confidence(face_distance, threshold=0.38):
    """Translate face distance to a percentage confidence score."""
    confidence = (1.0 - face_distance) * 100
    return round(confidence, 1)


# ──────────────────────────────────────────────────────────────
#  OPTIMIZED: Real-time Recognition Generator
#  Key changes:
#    1. ThreadedCamera — no blocking on camera.read()
#    2. HOG model — 5x faster than CNN on CPU
#    3. Process every 4th frame — smooth stream, fast AI
#    4. Cached encodings — no disk I/O per frame
#    5. Lower JPEG quality — faster encoding + smaller payload
#    6. Resize to 1/4 for detection but draw on full frame
#    7. Single-capture: attendance marked on FIRST recognition
#    8. Frontal face check: green flag only when face is straight
# ──────────────────────────────────────────────────────────────


def _is_frontal_face(face_landmarks, tolerance=0.35):
    """
    Check if a face is approximately frontal by analyzing
    the nose bridge position relative to the face bounds.
    Returns True if the face is looking straight at the camera.
    """
    if not face_landmarks:
        return True  # If no landmarks detected, assume frontal

    nose_bridge = face_landmarks.get('nose_bridge')
    chin = face_landmarks.get('chin')

    if not nose_bridge or not chin:
        return True  # Can't determine, assume frontal

    # Check horizontal symmetry: nose bridge x should be near center of face
    # Use chin points to determine face width
    left_x = chin[0][0]
    right_x = chin[-1][0]
    face_center_x = (left_x + right_x) / 2
    face_width = abs(right_x - left_x)

    if face_width == 0:
        return True

    nose_x = nose_bridge[len(nose_bridge) // 2][0]
    offset_ratio = abs(nose_x - face_center_x) / face_width

    return offset_ratio < tolerance


def generate_recognition_frames(lecture_id):
    """
    Non-generator wrapper that captures Flask config EAGERLY
    during the request context, then returns the actual frame generator.
    
    IMPORTANT: Python generators are lazy — body code doesn't execute until
    first next() call. By then Flask's request context is gone. So we
    capture everything here (which runs immediately during the request),
    then pass it to the inner generator.
    """
    from services.attendance_service import mark_attendance
    from services.student_service import get_student_by_roll
    from models.student import Student
    from extensions import db as ext_db

    # ── Eagerly capture config WHILE still in request context ──
    try:
        threshold = current_app.config['FACE_CONFIDENCE_THRESHOLD']
        min_detections = current_app.config['FACE_MIN_DETECTIONS']
        dataset_folder = current_app.config['DATASET_FOLDER']
        app = current_app._get_current_object()
    except RuntimeError:
        threshold = 0.38
        min_detections = 1
        dataset_folder = 'dataset'
        app = None

    # ── Also eagerly load encodings WHILE app context is available ──
    if app:
        with app.app_context():
            data = _load_encodings_cached()
    else:
        # Last resort: try loading directly from file
        pickle_path = os.path.join('encodings', 'encodings.pickle')
        try:
            with open(pickle_path, 'rb') as f:
                data = pickle.load(f)
        except Exception:
            data = {"encodings": [], "names": [], "rolls": []}

    logger.info(f'[ATTENDANCE] Starting recognition. lecture_id={lecture_id}, '
                f'threshold={threshold}, app={app is not None}, '
                f'encodings={len(data.get("encodings", []))}')

    # Return the actual generator with all captured values
    return _recognition_generator(
        lecture_id=lecture_id,
        threshold=threshold,
        dataset_folder=dataset_folder,
        app=app,
        data=data,
        mark_attendance=mark_attendance,
        get_student_by_roll=get_student_by_roll,
        Student=Student,
        ext_db=ext_db,
    )


def _recognition_generator(*, lecture_id, threshold, dataset_folder, app,
                            data, mark_attendance, get_student_by_roll,
                            Student, ext_db):
    """
    Inner generator that yields MJPEG frames with face recognition overlays.
    All Flask config values are pre-captured by the wrapper.
    """

    # JPEG encode params: quality 65 = good balance of speed vs clarity
    encode_params = [cv2.IMWRITE_JPEG_QUALITY, 65]

    # Track students whose attendance is already marked this session
    marked_students = set()  # set of roll numbers already marked

    # ── Fallback: no face_recognition library ──
    if not face_recognition:
        logger.error('[ATTENDANCE] face_recognition library not available!')
        cam = ThreadedCamera(0)
        try:
            fail_count = 0
            while True:
                ret, frame = cam.read()
                if not ret or frame is None:
                    fail_count += 1
                    if fail_count > 100:
                        break
                    time.sleep(0.05)
                    continue
                fail_count = 0
                ret, buffer = cv2.imencode('.jpg', frame, encode_params)
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        finally:
            cam.release()
        return

    known_encodings = data["encodings"]
    known_names = data["names"]
    known_rolls = data["rolls"]

    has_encodings = len(known_encodings) > 0
    logger.info(f'[ATTENDANCE] Generator started. {len(known_encodings)} encodings loaded.')

    # ── Start threaded camera ──
    cam = ThreadedCamera(0)
    logger.info('[ATTENDANCE] Camera started.')

    frame_count = 0
    fail_count = 0
    PROCESS_EVERY_N = 5  # Skip frames to keep stream smooth at HD resolution
    MAX_CAMERA_FAILURES = 150

    # Persist last detection results for drawing on skipped frames
    last_face_locations = []
    last_face_labels = []
    last_face_statuses = []  # 'frontal_marked', 'frontal_recognized', 'side', 'unknown'

    try:
        while True:
            ret, frame = cam.read()
            if not ret or frame is None:
                fail_count += 1
                if fail_count > MAX_CAMERA_FAILURES:
                    logger.error('[ATTENDANCE] Camera stopped responding.')
                    break
                time.sleep(0.05)
                continue
            fail_count = 0

            frame_count += 1

            # ── AI processing on every Nth frame ──
            if has_encodings and frame_count % PROCESS_EVERY_N == 0:
                try:
                    # Downscale to ~1/3: 1280x720 → ~426x240
                    # Still 3x more pixels than old 160x120, good for distance
                    small = cv2.resize(frame, (0, 0), fx=0.33, fy=0.33)
                    rgb_small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

                    # HOG model (fast), default upsample=1
                    face_locs = face_recognition.face_locations(rgb_small, model='hog')
                    face_encs = face_recognition.face_encodings(rgb_small, face_locs)

                    # Get face landmarks for frontal check
                    try:
                        face_landmarks_list = face_recognition.face_landmarks(rgb_small, face_locs)
                    except Exception:
                        face_landmarks_list = [None] * len(face_locs)

                    labels = []
                    statuses = []

                    for idx, face_encoding in enumerate(face_encs):
                        face_distances = face_recognition.face_distance(known_encodings, face_encoding)
                        label = "Unknown"
                        status = "unknown"

                        # Get landmarks for this face
                        landmarks = face_landmarks_list[idx] if idx < len(face_landmarks_list) else None
                        is_frontal = _is_frontal_face(landmarks)

                        if len(face_distances) > 0:
                            best_idx = np.argmin(face_distances)
                            if face_distances[best_idx] <= threshold:
                                name = known_names[best_idx].strip()
                                roll = known_rolls[best_idx].strip()
                                conf = _calculate_confidence(face_distances[best_idx], threshold)

                                # Already marked in this session?
                                if roll in marked_students:
                                    label = f"{name} - PRESENT"
                                    status = "frontal_marked"
                                elif not is_frontal:
                                    # Face recognized but not straight — show yellow
                                    label = f"{name} (Look straight)"
                                    status = "side"
                                    logger.debug(f'[ATTENDANCE] {name} detected but face not frontal.')
                                else:
                                    # Face is FRONTAL + RECOGNIZED → mark attendance!
                                    label = f"{name} ({conf}%)"
                                    status = "frontal_recognized"

                                    if app and lecture_id:
                                        try:
                                            with app.app_context():
                                                # Look up student
                                                student = get_student_by_roll(roll)

                                                if not student:
                                                    logger.info(f'[ATTENDANCE] Student {name} ({roll}) not in DB, auto-registering...')
                                                    # Direct DB insert to avoid current_app config issues
                                                    folder = os.path.join(dataset_folder, f"{name}_{roll}")
                                                    new_student = Student(
                                                        name=name,
                                                        roll_number=roll,
                                                        department='CSE',
                                                        image_folder=folder
                                                    )
                                                    try:
                                                        ext_db.session.add(new_student)
                                                        ext_db.session.commit()
                                                        student = new_student
                                                        logger.info(f'[ATTENDANCE] Auto-registered: {name} ({roll}) id={student.id}')
                                                    except Exception as reg_err:
                                                        ext_db.session.rollback()
                                                        logger.warning(f'[ATTENDANCE] Auto-register failed: {reg_err}')
                                                        # Maybe it was created by another thread
                                                        student = get_student_by_roll(roll)

                                                if student:
                                                    logger.info(f'[ATTENDANCE] Marking attendance: student_id={student.id}, lecture_id={lecture_id}, conf={conf}')
                                                    success, msg = mark_attendance(student.id, lecture_id, conf)
                                                    if success:
                                                        marked_students.add(roll)
                                                        label = f"{name} - PRESENT"
                                                        status = "frontal_marked"
                                                        logger.info(f'[ATTENDANCE] SUCCESS: {name} ({roll}) marked present! lecture={lecture_id}')
                                                    else:
                                                        # Already marked in DB from previous session
                                                        marked_students.add(roll)
                                                        label = f"{name} - PRESENT"
                                                        status = "frontal_marked"
                                                        logger.info(f'[ATTENDANCE] Already in DB: {name} ({roll}): {msg}')
                                                else:
                                                    logger.error(f'[ATTENDANCE] Could not find/create student: {name} ({roll})')
                                        except Exception as db_err:
                                            logger.error(f'[ATTENDANCE] DB error: {db_err}', exc_info=True)
                                    elif not app:
                                        logger.error('[ATTENDANCE] No Flask app reference! Cannot mark attendance.')
                                    elif not lecture_id:
                                        logger.error('[ATTENDANCE] No lecture_id! Cannot mark attendance.')

                        labels.append(label)
                        statuses.append(status)

                    last_face_locations = face_locs
                    last_face_labels = labels
                    last_face_statuses = statuses

                except Exception as ai_err:
                    logger.warning(f'[ATTENDANCE] Face recognition error on frame {frame_count}: {ai_err}', exc_info=True)

            # ── Draw bounding boxes ──
            for i, ((top, right, bottom, left), label) in enumerate(zip(last_face_locations, last_face_labels)):
                # Scale back up (detection was on ~1/3 frame)
                scale = 1.0 / 0.33
                top = int(top * scale)
                right = int(right * scale)
                bottom = int(bottom * scale)
                left = int(left * scale)

                status = last_face_statuses[i] if i < len(last_face_statuses) else "unknown"

                # Color coding:
                #   GREEN  = frontal + recognized/marked (attendance stored)
                #   YELLOW = recognized but face not straight
                #   RED    = unknown person
                if status in ("frontal_recognized", "frontal_marked"):
                    box_color = (0, 255, 0)    # GREEN — face straight, attendance stored
                elif status == "side":
                    box_color = (0, 255, 255)  # YELLOW — recognized but look straight
                else:
                    box_color = (0, 0, 255)    # RED — unknown

                # Draw rectangle around face
                cv2.rectangle(frame, (left, top), (right, bottom), box_color, 2)

                # Draw name label with background for readability
                label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.65, 2)[0]
                label_top = max(top - 30, 0)
                cv2.rectangle(frame, (left, label_top),
                              (left + label_size[0] + 10, label_top + label_size[1] + 10),
                              box_color, cv2.FILLED)
                cv2.putText(frame, label, (left + 5, label_top + label_size[1] + 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

                # Show 'PRESENT' indicator below box for marked students
                if status == "frontal_marked":
                    # Green checkmark indicator
                    cv2.putText(frame, "PRESENT", (left, bottom + 25),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            # ── Encode and yield frame ──
            ret, buffer = cv2.imencode('.jpg', frame, encode_params)
            if ret:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

    finally:
        cam.release()
        logger.info(f'[ATTENDANCE] Camera released. Marked {len(marked_students)} students: {marked_students}')
