import os
import pickle
try:
    import face_recognition
except ImportError:
    face_recognition = None

def train_faces():
    if not face_recognition: return "face_recognition library not available."
    dataset_dir = "dataset"
    known_encodings = []
    known_names = []
    known_rolls = []
    
    for folder in os.listdir(dataset_dir):
        if "_" not in folder: continue
        name, roll = folder.split('_', 1)
        folder_path = os.path.join(dataset_dir, folder)
        if not os.path.isdir(folder_path): continue
        
        for file in os.listdir(folder_path):
            img_path = os.path.join(folder_path, file)
            img = face_recognition.load_image_file(img_path)
            encodings = face_recognition.face_encodings(img)
            if encodings:
                known_encodings.append(encodings[0])
                known_names.append(name)
                known_rolls.append(roll)
                
    with open("encodings/encodings.pickle", "wb") as f:
        pickle.dump({"encodings": known_encodings, "names": known_names, "rolls": known_rolls}, f)
    
    return "Training completed successfully."
