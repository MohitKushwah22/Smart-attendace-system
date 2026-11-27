import cv2
import os
from modules.database_manager import get_db

def capture_student_faces(name, roll_number, department, max_images=20):
    folder = f"dataset/{name}_{roll_number}"
    os.makedirs(folder, exist_ok=True)
    
    with get_db() as conn:
        try:
            conn.execute("INSERT INTO students (name, roll_number, department, image_folder) VALUES (?, ?, ?, ?)",
                         (name, roll_number, department, folder))
        except Exception:
            pass # Ignore if duplicate exists

    cap = cv2.VideoCapture(0)
    # Using Haar cascade for simple face detection during capture
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    count = 0
    while count < max_images:
        ret, frame = cap.read()
        if not ret: break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, 1.3, 5)
        for (x,y,w,h) in faces:
            count += 1
            cv2.imwrite(f"{folder}/{count}.jpg", frame[y:y+h, x:x+w])
            cv2.rectangle(frame, (x,y), (x+w, y+h), (0,255,0), 2)
        cv2.imshow("Capturing", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()
