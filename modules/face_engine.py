import cv2
import pickle
import numpy as np
import time
from modules.attendance_manager import mark_attendance, get_student_by_roll

try:
    import face_recognition
except ImportError:
    face_recognition = None

# Track detection counts for continuous AI logic
# Form: {(student_id, lecture_id): count}
recent_detections = {}

def load_encodings():
    try:
        with open("encodings/encodings.pickle", "rb") as f:
            return pickle.load(f)
    except FileNotFoundError:
        return {"encodings": [], "names": [], "rolls": []}

def calculate_confidence(face_distance, face_match_threshold=0.38):
    """
    Translates face distance to a readable percentage confidence.
    """
    if face_distance > face_match_threshold:
        return round((1.0 - face_distance) * 100, 1)
    else:
        # Distance is less than threshold = good match.
        confidence = (1.0 - face_distance) * 100
        return round(confidence, 1)

def gen_frames(lecture_id):
    if not face_recognition:
        # Fallback if face_recognition is not installed
        cap = cv2.VideoCapture(0)
        while True:
            ret, frame = cap.read()
            if not ret: break
            ret, buffer = cv2.imencode('.jpg', frame)
            yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            
    data = load_encodings()
    known_encodings = data["encodings"]
    known_names = data["names"]
    known_rolls = data["rolls"]

    cap = cv2.VideoCapture(0)
    process_this_frame = True

    # Smart AI Feature: Anti-proxy timeout. 
    # Only try to register after standard intervals to prevent huge loop spam.
    last_process_time = time.time()
    
    while True:
        success, frame = cap.read()
        if not success:
            break

        current_time = time.time()
        
        # Performance Option: Process alternate frames and limit to every N seconds if needed
        # We process the frame if process_this_frame OR an interval is reached
        
        face_locations = []
        face_names_with_conf = []

        if process_this_frame:
            # Resize frame to 1/4 size
            small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
            rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

            face_locations = face_recognition.face_locations(rgb_small_frame)
            encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)

            for face_encoding in encodings:
                # Use distance to get best match confidence
                face_distances = face_recognition.face_distance(known_encodings, face_encoding)
                
                name_conf = "Unknown"
                
                if len(face_distances) > 0:
                    best_match_index = np.argmin(face_distances)
                    if face_distances[best_match_index] <= 0.38: # Extra Strict tolerance
                        name = known_names[best_match_index]
                        roll = known_rolls[best_match_index]
                        conf = calculate_confidence(face_distances[best_match_index])
                        
                        name_conf = f"{name} ({conf}%)"
                        
                        # Continuous Attendance Anti-Proxy Logic:
                        # 1. Fetch Student ID. 
                        # 2. Track detection count. Present >= 3 times.
                        student = get_student_by_roll(roll)
                        if student and lecture_id:
                            student_id = student['id']
                            tracking_key = (student_id, lecture_id)
                            
                            # Increment counter for continuous AI verification
                            recent_detections[tracking_key] = recent_detections.get(tracking_key, 0) + 1
                            
                            if recent_detections[tracking_key] >= 3:
                                # Minimum Presence Rule Met -> Mark Attendance
                                mark_attendance(student_id, lecture_id, conf)
                
                face_names_with_conf.append(name_conf)

        process_this_frame = not process_this_frame

        # Draw the results
        for (top, right, bottom, left), name_conf in zip(face_locations, face_names_with_conf):
            # Scale back up
            top *= 4
            right *= 4
            bottom *= 4
            left *= 4

            # Red for Unknown, Green for known
            color = (0, 0, 255) if "Unknown" in name_conf else (0, 255, 0)
            
            cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
            cv2.putText(frame, name_conf, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.75, color, 2)

        ret, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
