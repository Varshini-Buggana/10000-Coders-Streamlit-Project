import os
import streamlit as st 
from supabase import create_client 
import requests
import uuid
from dotenv import load_dotenv

load_dotenv()

if "id" not in st.session_state:
    st.warning("Please login first")
    st.stop()

if st.session_state.get("role") != "Trainer":
    st.error("Access denied")
    st.stop()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")

if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
    raise RuntimeError(
        "Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY "
        "in the environment or local .env file."
    )

sup_obj=create_client(SUPABASE_URL,SUPABASE_PUBLISHABLE_KEY)

st.title("Trainer_profile")


@st.dialog("TrainerProfile")
def CreateProfile():
    st.subheader("Trainer_Profile_Form")

    spec=st.text_input("Specialization",placeholder="Enter Specialization")
    exp=st.number_input("Experience")
    l_url=st.text_input("LinkedIn_URL",placeholder="Enter Linked url")
    profile_pic = st.file_uploader(
        "Upload Profile Picture",
        type=["jpg", "jpeg", "png"]
    )
    btn=st.button("Create")

    if btn:
        profile_pic_url = None
        if profile_pic is not None:

            file_name = f'{st.session_state["id"]}_{profile_pic.name}'

            upload_res = sup_obj.storage.from_("trainer_profiles").upload(
                path=file_name,
                file=profile_pic.getvalue(),
                file_options={
                    "content-type": profile_pic.type,
                }
            )

            profile_pic_url = sup_obj.storage.from_(
                "trainer_profiles"
            ).get_public_url(file_name)

        payload={
            "trainer_spec":spec,
            "trainer_exp":int(exp),
            "trainer_linked_url":l_url,
            "trainer_profile_pic": profile_pic_url,
            "user_id":st.session_state["id"]

        }

        res=requests.post("http://127.0.0.1:8000/trainer_profiles_create",json=payload)
        if res.status_code == 200:
            st.success("Profile created successfully")
            st.rerun()
        else:
            st.error("Profile creation failed")
            st.write(res.json())


@st.dialog("Update Trainer Profile")
def UpdateProfile(profile):

    st.write("Edit your existing profile details.")

    spec = st.text_input(
        "Specialization",
        value=profile["trainer_spec"] or ""
    )

    exp = st.number_input(
        "Experience (Years)",
        min_value=0,
        value=int(profile["trainer_exp"] or 0)
    )

    l_url = st.text_input(
        "LinkedIn URL",
        value=profile["trainer_linked_url"] or ""
    )

    st.write("Current Profile Picture")

    if profile["trainer_profile_pic"]:
        st.image(profile["trainer_profile_pic"], width=120)

    profile_pic = st.file_uploader(
        "Upload New Profile Picture",
        type=["jpg", "jpeg", "png"]
    )

    if st.button("Update Changes", type="primary"):

        user_id = st.session_state["id"]

        # Keep the existing picture if no new picture is uploaded
        profile_pic_url = profile["trainer_profile_pic"]

        # Upload new picture only if selected
        if profile_pic is not None:

            file_extension = profile_pic.name.split(".")[-1]

            file_name = (
                f"{user_id}_{uuid.uuid4()}.{file_extension}"
            )

            try:
                sup_obj.storage.from_(
                    "trainer_profiles"
                ).upload(
                    file_name,
                    profile_pic.getvalue()
                )

                profile_pic_url = sup_obj.storage.from_(
                    "trainer_profiles"
                ).get_public_url(file_name)

            except Exception as e:
                st.error(f"Image upload failed: {e}")
                st.stop()

        payload = {
            "user_id": user_id,
            "trainer_spec": spec,
            "trainer_exp": int(exp),
            "trainer_linked_url": l_url,
            "trainer_profile_pic": profile_pic_url
        }

        response = requests.put(
            "http://127.0.0.1:8000/trainer_profiles_update",
            json=payload
        )

        if response.status_code == 200:
            st.success("Trainer profile updated successfully!")
            st.rerun()
        else:
            st.error("Profile update failed.")
            st.write(response.text)

@st.dialog("Delete Options")
def DeleteOptions():

    st.warning("Choose what you want to delete.")

    delete_choice = st.radio(
        "Select deletion type:",
        [
            "Delete Trainer Profile Only",
            "Delete Entire Account"
        ]
    )

    if delete_choice == "Delete Trainer Profile Only":

        st.info(
            "Your trainer profile and profile picture "
            "will be deleted. Your login account will remain."
        )

    else:

        st.error(
            "Your entire account, including your trainer profile, "
            "will be permanently deleted. You cannot log in again."
        )

    confirm = st.checkbox(
        "I understand and want to proceed."
    )

    if st.button(
        "Confirm Delete",
        type="primary",
        disabled=not confirm
    ):

        user_id = st.session_state["id"]

        if delete_choice == "Delete Trainer Profile Only":

            response = requests.delete(
                "http://127.0.0.1:8000/delete_trainer_profile",
                json={
                    "user_id": user_id
                }
            )

            if response.status_code == 200:

                st.success("Trainer profile deleted successfully!")

                st.rerun()

            else:

                st.error("Profile deletion failed.")
                st.write(response.text)

        else:

            response = requests.delete(
                "http://127.0.0.1:8000/delete_trainer_account",
                json={
                    "user_id": user_id
                }
            )

            if response.status_code == 200:

                st.success("Your account has been deleted.")

                st.session_state.clear()

                st.switch_page("frontend.py")

            else:

                st.error("Account deletion failed.")
                st.write(response.text)

matched_profile_row=sup_obj.table("trainer_profiles2").select("*").eq("user_id",st.session_state["id"]).execute()

if len(matched_profile_row.data) == 0:

    st.info("No trainer profile found.")

    if st.button("Create Profile"):
        CreateProfile()

else:

    profile = matched_profile_row.data[0]

    st.subheader("My Trainer Profile")

    if profile["trainer_profile_pic"]:

        st.image(
            profile["trainer_profile_pic"],
            width=150
        )

    st.write("Specialization:", profile["trainer_spec"])

    st.write(
        "Experience:",
        profile["trainer_exp"],
        "years"
    )

    st.write("LinkedIn:", profile["trainer_linked_url"])

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Update Profile"):
            UpdateProfile(profile)

    with col2:
        if st.button("Delete Profile", type="primary"):
            DeleteOptions()