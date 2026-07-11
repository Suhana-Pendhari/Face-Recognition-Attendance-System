import os
import pickle
import numpy as np
import cv2
import face_recognition
import cvzone
from datetime import datetime, timedelta

from supabase_config import (
    FACE_MATCH_TOLERANCE,
    ensure_storage_bucket,
    fetch_all_student_ids,
    fetch_student_by_id,
    get_storage_bucket_name,
    get_students_table_name,
    get_supabase_client,
    update_student_attendance,
)


def load_encodings(encode_file_path: str):
    if not os.path.isfile(encode_file_path):
        raise RuntimeError(
            f"Missing {encode_file_path}. Run EncodeGenerator.py first to create face encodings "
            "from the photos in the Images folder."
        )

    with open(encode_file_path, "rb") as file:
        encode_list_known_with_ids = pickle.load(file)

    if len(encode_list_known_with_ids) == 2:
        encode_list_known, student_ids = encode_list_known_with_ids
        student_image_paths = {student_id: f"Images/{student_id}.jpg" for student_id in student_ids}
    else:
        encode_list_known, student_ids, student_image_paths = encode_list_known_with_ids

    if not encode_list_known:
        raise RuntimeError(
            "EncodeFile.p contains no face encodings. Run EncodeGenerator.py again after adding "
            "clear student photos to the Images folder."
        )

    if len(encode_list_known) != len(student_ids):
        raise RuntimeError(
            "EncodeFile.p is out of sync. Run EncodeGenerator.py again to rebuild face encodings."
        )

    return encode_list_known, student_ids, student_image_paths


def validate_database_students(client, student_ids: list[str]) -> None:
    db_student_ids = fetch_all_student_ids(client)
    if not db_student_ids:
        print(
            f"Warning: no students found in Supabase table '{get_students_table_name()}'. "
            "Run AddDatatoDatabase.py or add records in the Supabase dashboard."
        )
        return

    missing_ids = sorted(set(student_ids) - set(db_student_ids))
    if missing_ids:
        print(f"Warning: these encoded student IDs are missing in Supabase: {missing_ids}")

    print(f"Supabase students loaded: {len(db_student_ids)} | Encoded faces: {len(student_ids)}")


def draw_status(img, text, color):
    cvzone.putTextRect(img, text, (60, 140), scale=1.1, thickness=2, colorR=color)


CAM_SLOT_WIDTH = 640
CAM_SLOT_HEIGHT = 480
CAM_SLOT_X = 55
CAM_SLOT_Y = 162
STUDENT_PHOTO_SIZE = 216
STUDENT_PHOTO_X = 909
STUDENT_PHOTO_Y = 175


def parse_last_attendance_time(value) -> datetime:
    if value is None:
        return datetime.min

    text = str(value).strip()
    if not text:
        return datetime.min

    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue

    try:
        time_only = datetime.strptime(text, "%H:%M:%S")
        now = datetime.now()
        parsed = now.replace(
            hour=time_only.hour,
            minute=time_only.minute,
            second=time_only.second,
            microsecond=0,
        )
        if parsed > now:
            parsed -= timedelta(days=1)
        return parsed
    except ValueError:
        return datetime.min


def format_last_attendance_time(value, moment: datetime | None = None) -> str:
    moment = moment or datetime.now()
    sample = "" if value is None else str(value).strip()

    if len(sample) <= 8 and sample.count(":") == 2 and sample.count("-") == 0:
        return moment.strftime("%H:%M:%S")

    return moment.strftime("%Y-%m-%d %H:%M:%S")


def fit_image_to_slot(image, width: int, height: int):
    if not isinstance(image, np.ndarray) or image.size == 0:
        return None
    return cv2.resize(image, (width, height))



def run_attendance() -> None:
    client = get_supabase_client()
    bucket_name = get_storage_bucket_name()
    ensure_storage_bucket(client, bucket_name)

    camera_index = 0
    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)

    if not cap.isOpened():
        print(f"Error: Camera with index {camera_index} not initialized or not found.")
        return

    cap.set(3, 1280)
    cap.set(4, 720)

    imgBackground = cv2.imread("Resources/background.png")
    if imgBackground is None:
        print("Error: background image not found.")
        cap.release()
        return

    folder_mode_path = "Resources/Modes"
    mode_path_list = sorted(os.listdir(folder_mode_path))
    img_mode_list = [cv2.imread(os.path.join(folder_mode_path, path)) for path in mode_path_list]

    print("Loading Encode File ...")
    encode_list_known, student_ids, student_image_paths = load_encodings("EncodeFile.p")
    print(f"Encode File Loaded for students: {student_ids}")
    validate_database_students(client, student_ids)

    mode_type = 0
    counter = 0
    student_id = -1
    img_student = None
    student_info = None
    match_tolerance = FACE_MATCH_TOLERANCE

    try:
        while True:
            success, img = cap.read()
            if not success:
                print("Error: Failed to read a frame from the camera.")
                continue

            img_display = cv2.resize(img, (CAM_SLOT_WIDTH, CAM_SLOT_HEIGHT))
            img_small = cv2.resize(img_display, (0, 0), None, 0.5, 0.5)
            img_rgb = cv2.cvtColor(img_small, cv2.COLOR_BGR2RGB)

            if img_rgb.size == 0:
                print("Error: Image resizing failed.")
                continue

            face_locations = face_recognition.face_locations(img_rgb, model="hog")
            encode_current_frame = face_recognition.face_encodings(
                img_rgb, face_locations, num_jitters=1
            )

            imgBackground[CAM_SLOT_Y:CAM_SLOT_Y + CAM_SLOT_HEIGHT, CAM_SLOT_X:CAM_SLOT_X + CAM_SLOT_WIDTH] = img_display
            imgBackground[44:44 + 633, 808:808 + 414] = img_mode_list[mode_type]

            matched_this_frame = False

            if face_locations:
                for encode_face, face_loc in zip(encode_current_frame, face_locations):
                    face_distances = face_recognition.face_distance(encode_list_known, encode_face)
                    if len(face_distances) == 0:
                        continue

                    match_index = int(np.argmin(face_distances))
                    best_distance = float(face_distances[match_index])

                    y1, x2, y2, x1 = face_loc
                    y1, x2, y2, x1 = y1 * 2, x2 * 2, y2 * 2, x1 * 2
                    bbox = CAM_SLOT_X + x1, CAM_SLOT_Y + y1, x2 - x1, y2 - y1

                    if best_distance <= match_tolerance:
                        matched_this_frame = True
                        imgBackground = cvzone.cornerRect(imgBackground, bbox, rt=0)
                        student_id = student_ids[match_index]

                        if counter == 0:
                            draw_status(imgBackground, "Loading", (0, 200, 0))
                            cv2.imshow("Face Attendance", imgBackground)
                            cv2.waitKey(1)
                            counter = 1
                            mode_type = 1
                    else:
                        imgBackground = cvzone.cornerRect(imgBackground, bbox, rt=0)
                        draw_status(imgBackground, "Unknown Face", (0, 0, 200))

                if not matched_this_frame and counter == 0:
                    draw_status(imgBackground, "Face Detected", (255, 165, 0))

                if counter != 0:
                    if counter == 1:
                        student_info = fetch_student_by_id(client, student_id)
                        print(f"Matched student id={student_id}, info={student_info}")

                        if student_info is None:
                            draw_status(imgBackground, "Not In Database", (0, 0, 200))
                            mode_type = 3
                            counter = 0
                            imgBackground[44:44 + 633, 808:808 + 414] = img_mode_list[mode_type]
                            continue

                        storage_path = student_image_paths.get(student_id, f"Images/{student_id}.jpg")
                        try:
                            image_bytes = client.storage.from_(bucket_name).download(storage_path)
                            array = np.frombuffer(image_bytes, np.uint8)
                            img_student = cv2.imdecode(array, cv2.IMREAD_COLOR)
                        except Exception as exc:
                            print(f"Warning: could not download image for {student_id}: {exc}")
                            img_student = None

                        last_attendance_raw = student_info.get("last_attendance_time")
                        datetime_object = parse_last_attendance_time(last_attendance_raw)
                        seconds_elapsed = (datetime.now() - datetime_object).total_seconds()
                        print(f"Seconds since last attendance: {seconds_elapsed}")

                        if seconds_elapsed > 30:
                            student_info["total_attendance"] += 1
                            update_student_attendance(
                                client,
                                student_id,
                                student_info["total_attendance"],
                                format_last_attendance_time(last_attendance_raw),
                            )
                        else:
                            mode_type = 3
                            counter = 0
                            imgBackground[44:44 + 633, 808:808 + 414] = img_mode_list[mode_type]

                    if mode_type != 3 and student_info is not None:
                        if 10 < counter < 20:
                            mode_type = 2

                        imgBackground[44:44 + 633, 808:808 + 414] = img_mode_list[mode_type]

                        if counter <= 10:
                            cv2.putText(
                                imgBackground,
                                str(student_info["total_attendance"]),
                                (861, 125),
                                cv2.FONT_HERSHEY_COMPLEX,
                                1,
                                (255, 255, 255),
                                1,
                            )
                            cv2.putText(
                                imgBackground,
                                str(student_info["major"]),
                                (1006, 550),
                                cv2.FONT_HERSHEY_COMPLEX,
                                0.5,
                                (255, 255, 255),
                                1,
                            )
                            cv2.putText(
                                imgBackground,
                                str(student_id),
                                (1006, 493),
                                cv2.FONT_HERSHEY_COMPLEX,
                                0.5,
                                (255, 255, 255),
                                1,
                            )
                            cv2.putText(
                                imgBackground,
                                str(student_info["standing"]),
                                (910, 625),
                                cv2.FONT_HERSHEY_COMPLEX,
                                0.6,
                                (100, 100, 100),
                                1,
                            )
                            cv2.putText(
                                imgBackground,
                                str(student_info["year"]),
                                (1025, 625),
                                cv2.FONT_HERSHEY_COMPLEX,
                                0.6,
                                (100, 100, 100),
                                1,
                            )
                            cv2.putText(
                                imgBackground,
                                str(student_info["starting_year"]),
                                (1125, 625),
                                cv2.FONT_HERSHEY_COMPLEX,
                                0.6,
                                (100, 100, 100),
                                1,
                            )

                            (text_width, _), _ = cv2.getTextSize(
                                student_info["name"], cv2.FONT_HERSHEY_COMPLEX, 1, 1
                            )
                            offset = (414 - text_width) // 2
                            cv2.putText(
                                imgBackground,
                                str(student_info["name"]),
                                (808 + offset, 445),
                                cv2.FONT_HERSHEY_COMPLEX,
                                1,
                                (50, 50, 50),
                                1,
                            )

                            student_photo = fit_image_to_slot(
                                img_student, STUDENT_PHOTO_SIZE, STUDENT_PHOTO_SIZE
                            )
                            if student_photo is not None:
                                imgBackground[
                                    STUDENT_PHOTO_Y:STUDENT_PHOTO_Y + STUDENT_PHOTO_SIZE,
                                    STUDENT_PHOTO_X:STUDENT_PHOTO_X + STUDENT_PHOTO_SIZE,
                                ] = student_photo

                        counter += 1

                        if counter >= 20:
                            counter = 0
                            mode_type = 0
                            student_info = None
                            img_student = None
                            imgBackground[44:44 + 633, 808:808 + 414] = img_mode_list[mode_type]
            else:
                mode_type = 0
                counter = 0
                student_info = None
                draw_status(imgBackground, "Scanning...", (200, 200, 200))

            cv2.imshow("Face Attendance", imgBackground)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    except KeyboardInterrupt:
        print("Attendance system stopped.")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run_attendance()
