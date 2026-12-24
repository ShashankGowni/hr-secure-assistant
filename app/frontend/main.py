"""Streamlit frontend for HR Secure Assistant (auth + persisted chat + HR document UI)."""

import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="HR Secure Assistant",
    page_icon="🔒",
    layout="wide",
)

for key, default in {
    "access_token": None,
    "employee": None,
    "is_hr": False,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


def _headers():
    return {"Authorization": f"Bearer {st.session_state.access_token}"}


def _expire_session():
    st.session_state.access_token = None
    st.session_state.employee = None
    st.session_state.is_hr = False


def _check_response(response):
    if response.status_code == 401:
        _expire_session()
        st.warning("Your session has expired. Please log in again.")
        st.rerun()
    return response


def api_get(path, timeout=20):
    try:
        return _check_response(
            requests.get(f"{API_URL}{path}", headers=_headers(), timeout=timeout)
        )
    except requests.RequestException:
        st.error("Unable to connect to the backend.")
        return None


def api_post(path, *, json=None, data=None, files=None, timeout=60):
    try:
        return _check_response(
            requests.post(
                f"{API_URL}{path}",
                headers=_headers(),
                json=json,
                data=data,
                files=files,
                timeout=timeout,
            )
        )
    except requests.RequestException:
        st.error("Unable to connect to the backend.")
        return None


def api_delete(path, timeout=20):
    try:
        return _check_response(
            requests.delete(f"{API_URL}{path}", headers=_headers(), timeout=timeout)
        )
    except requests.RequestException:
        st.error("Unable to connect to the backend.")
        return None


def api_patch(path, timeout=20):
    try:
        return _check_response(
            requests.patch(f"{API_URL}{path}", headers=_headers(), timeout=timeout)
        )
    except requests.RequestException:
        st.error("Unable to connect to the backend.")
        return None


def login(email, password):
    try:
        response = requests.post(
            f"{API_URL}/auth/login",
            data={"username": email, "password": password},
            timeout=15,
        )
        if response.status_code != 200:
            if response.status_code == 401:
                st.error("Invalid email or password.")
            else:
                st.error("Login failed. Please try again.")
            return False

        token = response.json().get("access_token")
        headers = {"Authorization": f"Bearer {token}"}
        profile = requests.get(f"{API_URL}/auth/me", headers=headers, timeout=15)
        if profile.status_code != 200:
            st.error("Login succeeded, but profile retrieval failed.")
            return False

        st.session_state.access_token = token
        st.session_state.employee = profile.json()
        hr_check = requests.get(
            f"{API_URL}/auth/hr-dashboard", headers=headers, timeout=15
        )
        st.session_state.is_hr = hr_check.status_code == 200
        return True
    except requests.RequestException:
        st.error("Unable to connect to the backend.")
        return False


def _render_sources(sources):
    if not sources:
        return
    st.caption("Policy sources (authorized documents only):")
    for source in sources:
        label = source.get("title") or source.get("file_name") or "Document"
        page = source.get("page") or 0
        page_part = f", page {page}" if page else ""
        st.caption(
            f"- {label} (ID: {source.get('document_id')}, "
            f"chunk: {source.get('chunk_index')}{page_part})"
        )


def render_chat_tab():
    st.subheader("HR Policy Assistant")
    st.caption("Answers are grounded only in documents authorized for your role and country.")

    # Apply pending selection BEFORE the selectbox widget is instantiated.
    pending_selection = st.session_state.pop("pending_session_option", None)

    with st.sidebar:
        st.subheader("Chat Sessions")
        sessions_resp = api_get("/chat/sessions")
        sessions = sessions_resp.json() if sessions_resp and sessions_resp.status_code == 200 else []
        options = ["New chat"] + [
            f"{s['id']}: {s.get('title', 'Chat')}" for s in sessions
        ]
        if pending_selection and pending_selection in options:
            st.session_state.session_selector = pending_selection
        selected = st.selectbox("Choose a session", options=options, key="session_selector")
        active_session_id = None if selected == "New chat" else int(selected.split(":", 1)[0])
        if st.button("Clear all my chat history", use_container_width=True):
            resp = api_delete("/chat/history")
            if resp and resp.status_code == 200:
                st.success("Chat history cleared.")
                st.rerun()

    messages = []
    if active_session_id is not None:
        for s in sessions:
            if s["id"] == active_session_id:
                messages = s.get("messages", [])
                break

    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            _render_sources(message.get("sources"))

    question = st.chat_input("Ask your HR policy question...")
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Searching authorized HR policies..."):
                resp = api_post(
                    "/chat/ask",
                    json={"question": question, "session_id": active_session_id},
                    timeout=90,
                )
                if resp and resp.status_code == 200:
                    result = resp.json()
                    # Streamlit forbids changing a widget's session_state key after
                    # instantiation; defer the selection to the next rerun.
                    st.session_state.pending_session_option = (
                        f"{result['session_id']}: HR Policy Chat"
                    )
                    st.rerun()
                elif resp is not None:
                    st.error(f"Could not get an answer (HTTP {resp.status_code}).")


def render_documents_tab():
    st.subheader("Authorized HR Documents")
    resp = api_get("/documents/")
    docs = resp.json() if resp and resp.status_code == 200 else []

    if not docs:
        st.info("No documents are currently available for your role and country.")
    else:
        for doc in docs:
            with st.expander(f"{doc['title']} ({doc['country']} / {doc['allowed_role']})"):
                st.write(f"Category: {doc['category']} | File: {doc['file_name']}")
                cols = st.columns(2)
                with cols[0]:
                    if st.button("Download PDF", key=f"dl_{doc['id']}"):
                        file_resp = api_get(f"/documents/{doc['id']}/download")
                        if file_resp and file_resp.status_code == 200:
                            st.download_button(
                                "Save PDF",
                                data=file_resp.content,
                                file_name=os.path.basename(doc["file_name"]),
                                mime="application/pdf",
                                key=f"save_{doc['id']}",
                            )
                with cols[1]:
                    if st.session_state.is_hr and st.button(
                        "Deactivate", key=f"deact_{doc['id']}"
                    ):
                        patch_resp = api_patch(f"/documents/{doc['id']}/deactivate")
                        if patch_resp and patch_resp.status_code == 200:
                            st.success("Document deactivated and removed from retrieval.")
                            st.rerun()

    if st.session_state.is_hr:
        st.divider()
        st.subheader("HR: Upload PDF Policy")
        with st.form("upload_form"):
            title = st.text_input("Title")
            category = st.text_input("Category (e.g. Leave, Attendance)")
            country = st.text_input("Country (e.g. INDIA, USA, ALL)", value="INDIA")
            allowed_role = st.selectbox("Allowed role", ["Employee", "Manager", "HR", "All"])
            uploaded = st.file_uploader("PDF file", type=["pdf"])
            submitted = st.form_submit_button("Upload and Index", use_container_width=True)
            if submitted:
                if not (title and category and country and uploaded):
                    st.warning("Please complete all fields and select a PDF.")
                else:
                    response = api_post(
                        "/documents/upload",
                        data={
                            "title": title,
                            "category": category,
                            "country": country,
                            "allowed_role": allowed_role,
                        },
                        files={
                            "file": (
                                uploaded.name,
                                uploaded.getvalue(),
                                uploaded.type or "application/pdf",
                            )
                        },
                        timeout=180,
                    )
                    if response and response.status_code == 201:
                        st.success(
                            f"Uploaded and indexed {response.json().get('ingestion', {}).get('stored_chunks', 0)} chunks."
                        )
                        st.rerun()
                    elif response is not None:
                        st.error(f"Upload failed (HTTP {response.status_code}).")


if not st.session_state.access_token:
    st.title("HR Secure Assistant")
    st.caption("Secure AI-powered HR policy assistance")
    st.divider()
    with st.form("login_form"):
        st.subheader("Employee Login")
        email = st.text_input("Email address")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", use_container_width=True)
        if submitted:
            if not email or not password:
                st.warning("Please enter email and password.")
            elif login(email, password):
                st.rerun()
else:
    employee = st.session_state.employee
    st.title("HR Secure Assistant")
    st.success(f"Welcome, {employee['name']}!")

    with st.sidebar:
        st.subheader("Employee Profile")
        st.write(f"**Employee ID:** {employee['employee_id']}")
        st.write(f"**Email:** {employee['email']}")
        st.write(f"**Country:** {employee['country']}")
        st.divider()
        if st.button("Logout", use_container_width=True):
            _expire_session()
            st.rerun()

    tabs = ["💬 Ask HR"] + (["📁 Documents"] if st.session_state.is_hr else ["📁 My Documents"])
    chat_tab, docs_tab = st.tabs(tabs)
    with chat_tab:
        render_chat_tab()
    with docs_tab:
        render_documents_tab()
