import streamlit as st 
print(st)
import requests

st.title("Malla reddy Students Campus Training Program")

t1,t2=st.tabs(["Login","Register"])
# st.button()

with t1:
    with st.form("LoginForm"):
        email = st.text_input("", placeholder="Enter Email")
        password = st.text_input("", type="password", placeholder="Enter password")
        role = st.selectbox("", ["Trainer", "Student"])
        login_btn = st.form_submit_button("Login")

        if login_btn:
            payload = {
                "email": email,
                "password": password,
                "role": role
            }
            res_from_be = requests.post(
                "http://127.0.0.1:8000/login",
                json=payload
            )
            if res_from_be.status_code == 200:
                main_res = res_from_be.json()
                if main_res.get("status") == True:
                    st.session_state["status"] = True
                    st.session_state["role"] = main_res["role"]
                    st.session_state["id"] = main_res["id"]
                    if main_res["role"] == "Trainer":
                        st.switch_page("pages/trainer_dashboard.py")
                    elif main_res["role"] == "Student":
                        st.switch_page("pages/student_dashboard.py")
                else:
                    st.error(main_res.get(
                        "message",
                        "Profile does not exist. Please register first."
                    ))
            else:
                st.error("Unable to process login. Please try again.")
  

with t2:
    with st.form("RegisterForm"):
        name=st.text_input("",placeholder="Enter name")
        email=st.text_input("",placeholder="Enter email")
        password=st.text_input("",placeholder="Enter password",type="password")
        c_password=st.text_input("",placeholder="re-Enter password",type="password")
        role=st.selectbox("",["Trainer","Student"])
        reg_btn=st.form_submit_button("Register")

        if reg_btn:
            payload={
                "name":name,
                "email":email,
                "password":password,
                "role":role
            }

            if password == c_password:
                res_from_be=requests.post("http://127.0.0.1:8000/registration",json=payload)

                if res_from_be.status_code == 200:
                    main_res=res_from_be.json()
                    st.write(main_res)