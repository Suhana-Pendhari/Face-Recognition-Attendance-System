from supabase_config import get_supabase_client, get_students_table_name

client = get_supabase_client()
students_table = get_students_table_name()

students = [
    {
        "id": "4001",
        "name": "Tony Stark",
        "major": "Robotics",
        "starting_year": 2017,
        "total_attendance": 7,
        "standing": "G",
        "year": 4,
        "last_attendance_time": "2022-12-11 00:54:34"
    },
    {
        "id": "4002",
        "name": "Johney Depp",
        "major": "Economics",
        "starting_year": 2021,
        "total_attendance": 12,
        "standing": "B",
        "year": 1,
        "last_attendance_time": "2022-12-11 00:54:34"
    },
    {
        "id": "4003",
        "name": "Emma Whatson",
        "major": "Physics",
        "starting_year": 2020,
        "total_attendance": 7,
        "standing": "G",
        "year": 2,
        "last_attendance_time": "2022-12-11 00:54:34"
    },
    {
        "id": "4004",
        "name": "Harry Potter",
        "major": "Science",
        "starting_year": 2024,
        "total_attendance": 9,
        "standing": "A",
        "year": 2,
        "last_attendance_time": "2022-12-11 00:54:34"
    },
    {
        "id": "4005",
        "name": "Suhana Pendhari",
        "major": "Compute Science",
        "starting_year": 2023,
        "total_attendance": 12,
        "standing": "G",
        "year": 2,
        "last_attendance_time": "2022-12-11 00:54:34"
    }
]

response = client.table(students_table).upsert(students, on_conflict="id").execute()
if response.data is not None:
    print("Students uploaded to Supabase successfully.")
else:
    print("Failed to upload students to Supabase.")
    if getattr(response, "error", None):
        print(response.error)

