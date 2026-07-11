import os
from supabase import create_client, Client


def _load_dotenv() -> None:
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.isfile(env_path):
        return

    with open(env_path, encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


_load_dotenv()


def _normalize_supabase_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return url
    url = url.rstrip("/")
    if url.endswith("/rest/v1"):
        url = url[:-len("/rest/v1")]
    return url


SUPABASE_URL = _normalize_supabase_url(os.getenv("SUPABASE_URL", "").strip())
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
SUPABASE_STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "images").strip()
STUDENTS_TABLE = os.getenv("SUPABASE_STUDENTS_TABLE", "Students").strip() or "Students"
FACE_MATCH_TOLERANCE = float(os.getenv("FACE_MATCH_TOLERANCE", "0.55"))


def get_supabase_client() -> Client:
    key = SUPABASE_SERVICE_ROLE_KEY or SUPABASE_KEY
    if not SUPABASE_URL or not key:
        raise RuntimeError(
            "Supabase credentials are not configured. Create a .env file in the project root "
            "with SUPABASE_URL and SUPABASE_KEY (or SUPABASE_SERVICE_ROLE_KEY), then run again."
        )
    return create_client(SUPABASE_URL, key)


def get_storage_bucket_name() -> str:
    return SUPABASE_STORAGE_BUCKET or "images"


def get_students_table_name() -> str:
    return STUDENTS_TABLE


def _bucket_already_exists_error(exc: Exception) -> bool:
    message = str(exc).lower()
    return "409" in message or "duplicate" in message or "already exists" in message


def ensure_storage_bucket(client, bucket_name: str) -> None:
    try:
        buckets = client.storage.list_buckets()
        bucket_names = []
        if hasattr(buckets, "data"):
            bucket_names = [item.get("name") for item in buckets.data if isinstance(item, dict)]
        elif isinstance(buckets, dict):
            bucket_names = [item.get("name") for item in buckets.get("data", []) if isinstance(item, dict)]

        if bucket_name in bucket_names:
            return

        try:
            client.storage.create_bucket(bucket_name)
        except Exception as exc:
            if not _bucket_already_exists_error(exc):
                print(f"Warning: could not create storage bucket '{bucket_name}': {exc}")
    except Exception as exc:
        if not _bucket_already_exists_error(exc):
            print(f"Warning: could not verify/create storage bucket '{bucket_name}': {exc}")


def fetch_student_by_id(client: Client, student_id: str) -> dict | None:
    table_name = get_students_table_name()
    try:
        response = (
            client.table(table_name)
            .select("*")
            .eq("id", str(student_id))
            .limit(1)
            .execute()
        )
        rows = response.data or []
        if rows:
            return rows[0]
    except Exception as exc:
        print(f"Warning: could not fetch student '{student_id}' from '{table_name}': {exc}")

    for fallback_table in ("students", "Students"):
        if fallback_table == table_name:
            continue
        try:
            response = (
                client.table(fallback_table)
                .select("*")
                .eq("id", str(student_id))
                .limit(1)
                .execute()
            )
            rows = response.data or []
            if rows:
                print(f"Note: student records are stored in table '{fallback_table}'.")
                return rows[0]
        except Exception:
            continue

    return None


def update_student_attendance(client: Client, student_id: str, total_attendance: int, last_attendance_time: str) -> None:
    payload = {
        "total_attendance": total_attendance,
        "last_attendance_time": last_attendance_time,
    }
    for candidate in (get_students_table_name(), "Students", "students"):
        try:
            client.table(candidate).update(payload).eq("id", str(student_id)).execute()
            return
        except Exception:
            continue
    raise RuntimeError(f"Could not update attendance for student '{student_id}'.")


def fetch_all_student_ids(client: Client) -> list[str]:
    table_name = get_students_table_name()
    for candidate in (table_name, "Students", "students"):
        try:
            response = client.table(candidate).select("id").execute()
            rows = response.data or []
            if rows:
                return [str(row["id"]) for row in rows]
        except Exception:
            continue
    return []
