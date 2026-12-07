
import os
import streamlit as st
import requests
import uuid
import pandas as pd
from supabase import create_client
from dotenv import load_dotenv
import hashlib
import secrets

API_URL = "http://127.0.0.1:8000"

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")

if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
    raise RuntimeError(
        "Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY "
        "in the environment or local .env file."
    )

sup_obj = create_client(
    SUPABASE_URL,
    SUPABASE_PUBLISHABLE_KEY
)

if "id" not in st.session_state:
    st.warning("Please login first.")
    st.stop()

if st.session_state.get("role") != "Trainer":
    st.error("Access denied.")
    st.stop()

trainer_id = st.session_state["id"]

trainer_result = (
    sup_obj.table("users")
    .select("name")
    .eq("id", trainer_id)
    .execute()
)

trainer_name = trainer_result.data[0]["name"]

if not trainer_result.data:
    st.error("Trainer details not found.")
    st.stop()

COURSES = ["Python", "Java", "DS", "DA", "Gen", "Agentic"]


def fetch_students():
    try:
        response = requests.get(
            f"{API_URL}/trainer_students/{trainer_id}"
        )

        if response.status_code == 200:
            return response.json().get("students", [])

        st.error(response.text)
        return []

    except Exception as e:
        st.error(f"Unable to fetch students: {e}")
        return []


def upload_resume(uploaded_file):
    if uploaded_file is None:
        return None

    extension = uploaded_file.name.split(".")[-1].lower()

    file_name = f"{trainer_id}/{uuid.uuid4()}.{extension}"

    sup_obj.storage.from_("student_resumes").upload(
        file_name,
        uploaded_file.getvalue(),
        file_options={
            "content-type": uploaded_file.type,
            "upsert": "false"
        }
    )

    return file_name


def get_resume_link(resume_path):
    if not resume_path:
        return None

    result = sup_obj.storage.from_(
        "student_resumes"
    ).create_signed_url(resume_path, 3600)

    return result.get("signedURL") or result.get("signedUrl")


@st.dialog("Add Student")
def AddStudent():

    name = st.text_input(
        "Student Name",
        placeholder="Enter student name"
    )

    course = st.selectbox(
        "Choose Your Course",
        COURSES
    )

    # Fetch all trainers
    trainers_result = (
        sup_obj.table("users")
        .select("name")
        .eq("role", "Trainer")
        .execute()
    )

    trainer_names = list(dict.fromkeys(
        [row["name"] for row in trainers_result.data]
    ))

    if trainer_name not in trainer_names:
        trainer_names.insert(0, trainer_name)

    trainer_index = trainer_names.index(trainer_name)

    selected_trainer = st.selectbox(
        "Choose Trainer Name",
        trainer_names,
        index=trainer_index
    )

    email = st.text_input(
        "Email",
        placeholder="Enter email"
    )

    resume = st.file_uploader(
        "Resume",
        type=["pdf"]
    )

    if st.button("Add Student"):

        if not name.strip():
            st.warning("Please enter student name.")
            st.stop()

        if not email.strip():
            st.warning("Please enter email.")
            st.stop()

        resume_path = None

        try:

            if resume is not None:
                resume_path = upload_resume(resume)

            payload = {
                "student_name": name.strip(),
                "course": course,
                "trainer_name": selected_trainer,
                "email": email.strip(),
                "trainer_id": trainer_id,
                "resume_url": resume_path
            }

            res = requests.post(
                f"{API_URL}/add_student",
                json=payload
            )

            if res.status_code == 200:

                st.success("Student added successfully!")
                st.rerun()

            else:

                if resume_path:
                    sup_obj.storage.from_(
                        "student_resumes"
                    ).remove([resume_path])

                st.error(res.text)

        except Exception as e:

            if resume_path:
                try:
                    sup_obj.storage.from_(
                        "student_resumes"
                    ).remove([resume_path])
                except Exception:
                    pass

            st.error(f"Unable to add student: {e}")


@st.dialog("Edit Student")
def EditStudent():

    students = fetch_students()

    if not students:
        st.info("No students available to edit.")
        return

    student_options = {
        f'{s["student_name"]} - {s["course"]} (ID: {s["id"]})': s
        for s in students
    }

    selected = st.selectbox(
        "Select Student",
        list(student_options.keys())
    )

    student = student_options[selected]

    student_name = st.text_input(
        "Student Name",
        value=student["student_name"]
    )

    course_index = (
        COURSES.index(student["course"])
        if student["course"] in COURSES else 0
    )

    course = st.selectbox(
        "Course",
        COURSES,
        index=course_index
    )

    trainer_name_input = st.text_input(
        "Trainer Name",
        value=student.get("trainer_name", trainer_name)
    )

    email = st.text_input(
        "Email",
        value=student.get("email", "")
    )

    if student.get("resume_url"):
        st.write("Existing resume is uploaded.")

    new_resume = st.file_uploader(
        "Upload New Resume (Optional)",
        type=["pdf"],
        key=f"edit_resume_{student['id']}"
    )

    if st.button("Save Changes", type="primary"):

        if not student_name.strip():
            st.warning("Please enter student name.")
            st.stop()

        if not email.strip():
            st.warning("Please enter email.")
            st.stop()

        new_resume_path = student.get("resume_url")

        try:

            # Upload new resume only if selected
            if new_resume is not None:
                new_resume_path = upload_resume(new_resume)

            payload = {
                "trainer_id": trainer_id,
                "student_name": student_name.strip(),
                "course": course,
                "trainer_name": trainer_name_input.strip(),
                "email": email.strip(),
                "resume_url": new_resume_path
            }

            response = requests.put(
                f'{API_URL}/trainer_students_update/{student["id"]}',
                json=payload
            )

            if response.status_code == 200:

                st.success("Student updated successfully!")
                st.rerun()

            else:

                # Remove newly uploaded resume if update fails
                if new_resume is not None and new_resume_path:
                    sup_obj.storage.from_(
                        "student_resumes"
                    ).remove([new_resume_path])

                st.error(response.text)

        except Exception as e:

            if new_resume is not None and new_resume_path:
                try:
                    sup_obj.storage.from_(
                        "student_resumes"
                    ).remove([new_resume_path])
                except Exception:
                    pass

            st.error(f"Unable to update student: {e}")


@st.dialog("Delete Student")
def DeleteStudent():

    students = fetch_students()

    if not students:
        st.info("No students available to delete.")
        return

    student_options = {
        f'{s["student_name"]} - {s["course"]} (ID: {s["id"]})': s
        for s in students
    }

    selected = st.selectbox(
        "Select Student to Delete",
        list(student_options.keys())
    )

    student = student_options[selected]

    st.warning(
        f'Are you sure you want to delete {student["student_name"]}?'
    )

    confirm = st.checkbox(
        "I understand and want to delete this student."
    )

    if st.button(
        "Confirm Delete",
        type="primary",
        disabled=not confirm
    ):

        response = requests.delete(
            f'{API_URL}/trainer_students_delete/{student["id"]}',
            params={"trainer_id": trainer_id}
        )

        if response.status_code == 200:
            st.success("Student deleted successfully!")
            st.rerun()

        else:
            st.error(response.text)


# ---------------- MAIN PAGE ----------------

st.title("My Students")

col1, col2, col3 = st.columns(3)

with col1:
    if st.button("➕ Add Student", use_container_width=True):
        AddStudent()

with col2:
    if st.button("✏️ Edit Student", use_container_width=True):
        EditStudent()

with col3:
    if st.button("🗑️ Delete Student", use_container_width=True):
        DeleteStudent()


st.divider()

st.subheader("View Students")

students = fetch_students()

if students:

    df = pd.DataFrame(students)

    df = df[
        [
            "id",
            "student_name",
            "course",
            "trainer_name",
            "email",
            "resume_url"
        ]
    ]

    df.columns = [
        "Student ID",
        "Student Name",
        "Course",
        "Trainer Name",
        "Email",
        "Resume"
    ]

    # Display resume upload status instead of private storage path
    df["Resume"] = df["Resume"].apply(
        lambda x: "Uploaded" if x else "Not Uploaded"
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    st.caption(f"Total Students: {len(students)}")

else:
    st.info("No students added yet.")
