import cv2
import face_recognition
import pickle
import os

from supabase_config import get_supabase_client, get_storage_bucket_name, ensure_storage_bucket

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def encode_face(img):
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    face_locations = face_recognition.face_locations(rgb, model="hog")
    if not face_locations:
        return None
    encodings = face_recognition.face_encodings(rgb, face_locations, num_jitters=1)
    if not encodings:
        return None
    return encodings[0]


def upload_student_image(client, bucket_name, local_path, storage_path):
    with open(local_path, "rb") as image_file:
        file_bytes = image_file.read()

    try:
        client.storage.from_(bucket_name).upload(
            storage_path,
            file_bytes,
            {"content-type": "application/octet-stream", "upsert": "true"},
        )
        print(f"Uploaded: {storage_path}")
    except TypeError:
        try:
            client.storage.from_(bucket_name).update(storage_path, file_bytes)
            print(f"Updated: {storage_path}")
        except Exception as exc:
            print(f"Upload failed for {storage_path}: {exc}")
    except Exception as exc:
        print(f"Upload failed for {storage_path}: {exc}")


def main() -> None:
    client = None
    bucket_name = get_storage_bucket_name()
    try:
        client = get_supabase_client()
        ensure_storage_bucket(client, bucket_name)
    except RuntimeError as exc:
        print(f"Warning: {exc}")
        print("Continuing without Supabase uploads. Face encodings will still be saved locally.")

    folder_path = "Images"
    if not os.path.isdir(folder_path):
        raise RuntimeError(f"Missing '{folder_path}' folder. Add one photo per student (e.g. 4001.jpg).")

    encode_list_known = []
    student_ids = []
    student_image_paths = {}

    for path in sorted(os.listdir(folder_path)):
        extension = os.path.splitext(path)[1].lower()
        if extension not in IMAGE_EXTENSIONS:
            continue

        local_path = os.path.join(folder_path, path)
        img = cv2.imread(local_path)
        if img is None:
            print(f"Error loading image: {path}")
            continue

        student_id = os.path.splitext(path)[0]
        encoding = encode_face(img)
        if encoding is None:
            print(f"No face found in image: {path}")
            continue

        storage_path = f"Images/{path}"
        if client is not None:
            upload_student_image(client, bucket_name, local_path, storage_path)

        encode_list_known.append(encoding)
        student_ids.append(student_id)
        student_image_paths[student_id] = storage_path

    if not encode_list_known:
        raise RuntimeError(
            "No face encodings were created. Add clear front-facing photos to the Images folder, "
            "then run EncodeGenerator.py again."
        )

    print(f"Encoding complete for {len(student_ids)} students: {student_ids}")

    encode_list_known_with_ids = [encode_list_known, student_ids, student_image_paths]
    with open("EncodeFile.p", "wb") as file:
        pickle.dump(encode_list_known_with_ids, file)
    print("EncodeFile.p saved successfully.")


if __name__ == "__main__":
    main()
