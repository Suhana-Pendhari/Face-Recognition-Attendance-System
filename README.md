# Face Recognition Attendance System

A Python attendance system that uses **OpenCV** and **face_recognition** to identify students from a webcam, then stores and updates attendance records in **Supabase**.

## Features

- Real-time face detection and recognition from webcam
- Student profile display with photo, name, major, and attendance count
- Attendance stored in Supabase (PostgreSQL + Storage)
- Duplicate scan protection (30-second cooldown per student)
- Easy enrollment: add a photo + database record, regenerate encodings, and run

## Project Structure

```
FaceRecognitionAttendanceSystem/
├── main.py                 # Run the attendance app (webcam + UI)
├── EncodeGenerator.py      # Create face encodings from Images/ and upload to Supabase Storage
├── AddDatatoDatabase.py    # Seed student records into Supabase
├── supabase_config.py      # Supabase client and shared helpers
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template (copy to .env)
├── Images/                 # Student enrollment photos (e.g. 4001.jpg)
├── Resources/
│   ├── background.png      # UI background
│   └── Modes/              # UI mode images (loading, success, error)
└── EncodeFile.p            # Generated encodings (created by EncodeGenerator.py)
```

## Prerequisites

- Python 3.10+
- Webcam
- [Supabase](https://supabase.com/) account and project

## Supabase Setup

### 1. Create the `Students` table

In the Supabase SQL Editor, run:

```sql
create table if not exists "Students" (
  id text primary key,
  name text not null,
  major text,
  starting_year integer,
  total_attendance integer default 0,
  standing text,
  year integer,
  last_attendance_time text
);
```

### 2. Create a Storage bucket

- Go to **Storage** in Supabase
- Create a bucket named `images`
- Make it **public** if you want student photos to load in the UI without extra policies

### 3. Get API credentials

From **Project Settings → API**, copy:

- Project URL
- **service_role** key (recommended for this app)

## Local Setup

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd FaceRecognitionAttendanceSystem
```

### 2. Create a virtual environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note:** `face-recognition` depends on `dlib`. On Windows, installing a prebuilt wheel is usually easiest. If install fails, install [CMake](https://cmake.org/) and Visual Studio Build Tools, then retry.

### 4. Configure environment variables

Copy the example file and add your Supabase credentials:

```bash
copy .env.example .env   # Windows
cp .env.example .env     # macOS / Linux
```

Edit `.env`:

```env
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
SUPABASE_STORAGE_BUCKET=images
SUPABASE_STUDENTS_TABLE=Students
FACE_MATCH_TOLERANCE=0.55
```

**Important:** Never commit `.env` to GitHub. It is listed in `.gitignore`.

## Usage

Run these scripts in order the first time:

```bash
# 1. Upload sample student records to Supabase
python AddDatatoDatabase.py

# 2. Generate face encodings from Images/ and upload photos to Storage
python EncodeGenerator.py

# 3. Start the attendance system
python main.py
```

Press **`q`** to quit the attendance window.

## Adding a New Student

1. Add a clear front-facing photo to `Images/` named with the student ID:
   - Example: `4006.jpg`
2. Add the student record in `AddDatatoDatabase.py` (or insert directly in Supabase)
3. Run:

```bash
python AddDatatoDatabase.py
python EncodeGenerator.py
```

4. Run `python main.py` and scan the enrolled face

## How It Works

1. `EncodeGenerator.py` reads photos from `Images/`, detects faces, and saves encodings to `EncodeFile.p`
2. `main.py` loads encodings and opens the webcam
3. Detected faces are compared against known encodings
4. On a match, student data is fetched from Supabase and attendance is updated
5. The UI shows student details and a profile photo from Supabase Storage

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `SUPABASE_URL` | Yes | Your Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes* | Service role key (bypasses RLS) |
| `SUPABASE_KEY` | Yes* | Anon key (alternative if RLS policies allow) |
| `SUPABASE_STORAGE_BUCKET` | No | Storage bucket name (default: `images`) |
| `SUPABASE_STUDENTS_TABLE` | No | Table name (default: `Students`) |
| `FACE_MATCH_TOLERANCE` | No | Face match threshold (default: `0.55`) |

\* Provide either `SUPABASE_SERVICE_ROLE_KEY` or `SUPABASE_KEY`.

## Troubleshooting

| Issue | Solution |
|---|---|
| Camera opens but no match | Use a face that matches an enrolled photo in `Images/` |
| `Unknown Face` shown | Person is not enrolled, or photo quality/lighting is poor |
| `Not In Database` shown | Face matched but student ID missing in Supabase |
| Supabase connection error | Check `.env` URL and API key |
| Missing `EncodeFile.p` | Run `python EncodeGenerator.py` |
| Attendance not updating | Ensure `last_attendance_time` column accepts text/time values |

## Tech Stack

- Python
- OpenCV
- face_recognition / dlib
- cvzone
- Supabase (PostgreSQL + Storage)

## License

This project is open source and available for educational use.
