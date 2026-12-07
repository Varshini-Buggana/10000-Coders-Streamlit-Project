import os
from fastapi import FastAPI, HTTPException
from supabase import create_client
from urllib.parse import unquote
from dotenv import load_dotenv
fastapi_obj=FastAPI()

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY or not SUPABASE_SECRET_KEY:
    raise RuntimeError(
        "Set SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, and "
        "SUPABASE_SECRET_KEY in the environment or local .env file."
    )

sup_obj=create_client(SUPABASE_URL,SUPABASE_PUBLISHABLE_KEY)

admin_sup_obj = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)

# uvicorn filename:obj_name --reload 
# uvicorn be:fastapi_obj --reload

@fastapi_obj.post("/trainer_profiles_create")
def create_profile(incoming_data_from_create_profile_dailog_box:dict):
    res_from_trainer_profiles_table=sup_obj.table("trainer_profiles2").insert(incoming_data_from_create_profile_dailog_box).execute()
    print(res_from_trainer_profiles_table)
    main_res=res_from_trainer_profiles_table.data[0]
    return {
        "spec":main_res["trainer_spec"],
        "exp":main_res["trainer_exp"],
        "url":main_res["trainer_linked_url"]
    }

@fastapi_obj.post("/login")
def login__(incoming_data_from_login_form :dict):
    try:
        list__ = (
            sup_obj.table("users")
            .select("*")
            .eq("email", incoming_data_from_login_form["email"])
            .eq("password", incoming_data_from_login_form["password"])
            .eq("role", incoming_data_from_login_form["role"])
            .execute()
        )

        if not list__.data:
            return {
                "status": False,
                "message": "Profile does not exist. Please register first."
            }

        user = list__.data[0]

        return {
            "status": True,
            "id": user["id"],
            "role": user["role"],
            "email": user["email"],
            "message": "Login successful"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@fastapi_obj.post("/registration")
def reg__(incoming_data_from_reg_form : dict): # type annotation
    print(incoming_data_from_reg_form) 
    # data insertimg to tavle in supabase 

    res_from_table=sup_obj.table("users").insert(incoming_data_from_reg_form).execute()
    print(res_from_table,"res from supabase")

    if res_from_table.data:
        return {
            "message":"successfully registered"
        }

def delete_trainer_image(user_id):

    # Find trainer profile
    profile_res = (
        admin_sup_obj.table("trainer_profiles2")
        .select("trainer_profile_pic")
        .eq("user_id", user_id)
        .execute()
    )

    if profile_res.data:

        image_url = profile_res.data[0]["trainer_profile_pic"]

        if image_url:

            # Extract image path from public URL
            image_path = unquote(
                image_url.split("/trainer_profiles/")[-1]
            )

            # Delete image from Supabase Storage
            admin_sup_obj.storage.from_(
                "trainer_profiles"
            ).remove([image_path])


# OPTION 1: Delete only trainer profile

@fastapi_obj.delete("/delete_trainer_profile")
def delete_trainer_profile(incoming_data: dict):

    user_id = incoming_data["user_id"]

    try:

        delete_trainer_image(user_id)

        res = (
            admin_sup_obj.table("trainer_profiles2")
            .delete()
            .eq("user_id", user_id)
            .execute()
        )

        return {
            "status": True,
            "message": "Trainer profile deleted successfully"
        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# OPTION 2: Delete entire trainer account

@fastapi_obj.delete("/delete_trainer_account")
def delete_trainer_account(incoming_data: dict):

    user_id = incoming_data["user_id"]

    try:

        # First delete the trainer's profile picture
        delete_trainer_image(user_id)

        # Delete user record
        # Trainer profile gets deleted automatically
        # because of ON DELETE CASCADE

        res = (
            admin_sup_obj.table("users")
            .delete()
            .eq("id", user_id)
            .execute()
        )

        if not res.data:
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )

        return {
            "status": True,
            "message": "Trainer account deleted successfully"
        }

    except HTTPException:
        raise

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


@fastapi_obj.put("/trainer_profiles_update")
def trainer_profiles_update(incoming_data: dict):
    try:
        user_id = incoming_data["user_id"]

        # Get the existing profile
        existing_res = (
            admin_sup_obj.table("trainer_profiles2")
            .select("*")
            .eq("user_id", user_id)
            .execute()
        )

        if not existing_res.data:
            raise HTTPException(
                status_code=404,
                detail="Trainer profile does not exist."
            )

        old_image_url = existing_res.data[0]["trainer_profile_pic"]
        new_image_url = incoming_data.get(
            "trainer_profile_pic",
            old_image_url
        )

        # Update existing profile
        update_res = (
            admin_sup_obj.table("trainer_profiles2")
            .update({
                "trainer_spec": incoming_data["trainer_spec"],
                "trainer_exp": incoming_data["trainer_exp"],
                "trainer_linked_url": incoming_data["trainer_linked_url"],
                "trainer_profile_pic": new_image_url
            })
            .eq("user_id", user_id)
            .execute()
        )

        # Remove the old picture only when a new picture was uploaded
        if old_image_url and new_image_url != old_image_url:
            marker = "/storage/v1/object/public/trainer_profiles/"

            if marker in old_image_url:
                old_image_path = unquote(
                    old_image_url.split(marker, 1)[1].split("?", 1)[0]
                )

                try:
                    admin_sup_obj.storage.from_(
                        "trainer_profiles"
                    ).remove([old_image_path])
                except Exception:
                    pass

        return {
            "status": True,
            "message": "Trainer profile updated successfully."
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



def get_resume_path(resume_url):
    if not resume_url:
        return None

    # resume_url already contains the private storage path
    return resume_url


def delete_student_resume(resume_url):
    path = get_resume_path(resume_url)

    if path:
        admin_sup_obj.storage.from_("student_resumes").remove([path])


@fastapi_obj.get("/trainer_students/{trainer_id}")
def get_trainer_students(trainer_id: str):
    try:
        result = (
            admin_sup_obj.table("trainer_students")
            .select("*")
            .eq("trainer_id", trainer_id)
            .order("created_at", desc=True)
            .execute()
        )

        return {
            "status": True,
            "students": result.data
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@fastapi_obj.post("/add_student")
def add_student__(payload: dict):
    try:
        res = (
            admin_sup_obj.table("trainer_students")
            .insert(payload)
            .execute()
        )

        if not res.data:
            raise HTTPException(
                status_code=500,
                detail="Student could not be created"
            )

        main_res = res.data[0]

        credentials_payload = {
            "student_id": main_res["id"],
            "trainer_id": main_res["trainer_id"],
            "email": main_res["email"],
            "password": "123456",
            "course": main_res["course"]
        }

        try:
            admin_sup_obj.table("student_credentials").insert(
                credentials_payload
            ).execute()

        except Exception as credentials_error:
            try:
                rollback_res = (
                    admin_sup_obj.table("trainer_students")
                    .delete()
                    .eq("id", main_res["id"])
                    .eq("trainer_id", main_res["trainer_id"])
                    .execute()
                )

                if not rollback_res.data:
                    raise Exception("Student record could not be removed")

            except Exception as rollback_error:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Student credentials could not be created, and "
                        f"student rollback failed: {rollback_error}"
                    )
                )

            raise HTTPException(
                status_code=500,
                detail=(
                    "Student credentials could not be created. "
                    f"Student record was removed: {credentials_error}"
                )
            )

        return {
            "status": True,
            "data": main_res
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@fastapi_obj.put("/trainer_students_update/{student_id}")
def update_trainer_student(student_id: int, incoming_data: dict):
    try:
        trainer_id = incoming_data["trainer_id"]

        # Get existing student
        existing = (
            admin_sup_obj.table("trainer_students")
            .select("*")
            .eq("id", student_id)
            .eq("trainer_id", trainer_id)
            .execute()
        )

        if not existing.data:
            raise HTTPException(
                status_code=404,
                detail="Student not found"
            )

        old_resume = existing.data[0].get("resume_url")

        # Keep old resume if no new resume is uploaded
        new_resume = incoming_data.get("resume_url") or old_resume

        # Update student details
        result = (
            admin_sup_obj.table("trainer_students")
            .update({
                "student_name": incoming_data["student_name"],
                "course": incoming_data["course"],
                "trainer_name": incoming_data["trainer_name"],
                "email": incoming_data["email"],
                "resume_url": new_resume
            })
            .eq("id", student_id)
            .eq("trainer_id", trainer_id)
            .execute()
        )

        # Delete old resume only if a new resume was uploaded
        if old_resume and new_resume != old_resume:
            try:
                delete_student_resume(old_resume)
            except Exception:
                pass

        return {
            "status": True,
            "message": "Student updated successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@fastapi_obj.delete("/trainer_students_delete/{student_id}")
def delete_trainer_student(student_id: int, trainer_id: str):
    try:
        # Get existing student
        existing = (
            admin_sup_obj.table("trainer_students")
            .select("*")
            .eq("id", student_id)
            .eq("trainer_id", trainer_id)
            .execute()
        )

        if not existing.data:
            raise HTTPException(
                status_code=404,
                detail="Student not found"
            )

        resume_url = existing.data[0].get("resume_url")

        # Delete student record
        result = (
            admin_sup_obj.table("trainer_students")
            .delete()
            .eq("id", student_id)
            .eq("trainer_id", trainer_id)
            .execute()
        )

        # Delete associated resume
        if resume_url:
            try:
                delete_student_resume(resume_url)
            except Exception:
                pass

        return {
            "status": True,
            "message": "Student deleted successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
