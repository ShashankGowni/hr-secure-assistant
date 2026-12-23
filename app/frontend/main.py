
import streamlit as st
import requests
import os

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="HR Secure Assistant",
    page_icon="🤖",
    layout="wide"
)

# Initialize login session
if "access_token" not in st.session_state:
    st.session_state.access_token = None

if "employee" not in st.session_state:
    st.session_state.employee = None


def login(email, password):
    try:
        response = requests.post(
            f"{API_URL}/auth/login",
            data={
    "username": email,
    "password": password
},
            timeout=15
        )

        if response.status_code == 200:
            token = response.json()["access_token"]

            # Fetch authenticated employee profile
            profile_response = requests.get(
                f"{API_URL}/auth/me",
                headers={
                    "Authorization": f"Bearer {token}"
                },
                timeout=15
            )

            if profile_response.status_code == 200:
                st.session_state.access_token = token
                st.session_state.employee = profile_response.json()
                return True

            st.error("Login succeeded, but profile retrieval failed.")
            return False

        if response.status_code == 401:
            st.error("Invalid email or password.")
        else:
            st.error(f"Login failed: {response.text}")

    except requests.RequestException as error:
        st.error(f"Unable to connect to backend: {error}")

    return False


# Login page
if not st.session_state.access_token:

    st.title("HR Secure Assistant")
    st.caption("Secure AI-powered HR policy assistance")

    st.divider()

    with st.form("login_form"):
        st.subheader("Employee Login")

        email = st.text_input("Email address")
        password = st.text_input(
            "Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Login",
            use_container_width=True
        )

        if submitted:
            if not email or not password:
                st.warning("Please enter email and password.")
            elif login(email, password):
                st.rerun()


else:
    st.title("HR Secure Assistant")

    employee = st.session_state.employee
    token = st.session_state.access_token

    st.success(f"Welcome, {employee['name']}!")

    with st.sidebar:
        st.subheader("Employee Profile")
        st.write(f"**Employee ID:** {employee['employee_id']}")
        st.write(f"**Email:** {employee['email']}")
        st.write(f"**Country:** {employee['country']}")

        if st.button("Logout"):
            st.session_state.access_token = None
            st.session_state.employee = None
            st.session_state.chat_history = []
            st.rerun()

    st.divider()

    st.subheader("HR Policy Assistant")
    st.caption("Ask questions about your company's HR policies.")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Display previous messages
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message.get("sources"):
                st.caption("Policy sources:")
                for source in message["sources"]:
                    st.write(
                        f"Document ID: {source['document_id']}, "
                        f"Chunk: {source['chunk_index']}"
                    )

    # Employee question input
    question = st.chat_input("Ask your HR policy question...")

    if question:
        st.session_state.chat_history.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("Searching HR policies and generating answer..."):
                try:
                    response = requests.post(
                        f"{API_URL}/chat/ask",
                        json={"question": question},
                        headers={
                            "Authorization": f"Bearer {token}"
                        },
                        timeout=60
                    )

                    if response.status_code == 200:
                        result = response.json()
                        answer = result.get("answer", "No answer returned.")
                        sources = result.get("sources", [])

                        st.markdown(answer)

                        if sources:
                            st.caption("Policy sources:")
                            for source in sources:
                                st.write(
                                    f"Document ID: {source['document_id']}, "
                                    f"Chunk: {source['chunk_index']}"
                                )

                        st.session_state.chat_history.append({
                            "role": "assistant",
                            "content": answer,
                            "sources": sources
                        })

                    elif response.status_code == 401:
                        st.error("Your session has expired. Please log in again.")

                    else:
                        st.error(
                            f"Chat API error ({response.status_code}): "
                            f"{response.text}"
                        )

                except requests.RequestException as error:
                    st.error(f"Unable to connect to backend: {error}")
