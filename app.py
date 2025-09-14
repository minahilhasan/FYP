import openai
import streamlit as st
import sqlite3
from fuzzywuzzy import fuzz
from docx import Document
import os
import re
import tempfile
import shutil
import numpy as np
import os

openai.api_key = os.environ["OPENAI_API_KEY"]


def extract_legal_details(paragraph: str):
    response = openai.ChatCompletion.create(
        model="gpt-4o-mini",
        messages=[ 
            {"role": "system", "content": "You are a helpful legal assistant."},
            {"role": "user", "content": f"Extract the important legal details from the following paragraph:\n\n{paragraph}"}
        ],
        max_tokens=150,
        temperature=0.5,
    )
    return response['choices'][0]['message']['content']

def transcribe_audio(audio_file):
    audio = openai.Audio.transcribe(
        model="whisper-1",
        file=audio_file,
        language="en"
    )
    return audio['text']

def connect_to_db():
    conn = sqlite3.connect('user.db')
    cursor = conn.cursor()
    return conn, cursor

def get_embedding(text):
    response = openai.Embedding.create(
        input=text,
        model="text-embedding-ada-002"
    )
    return np.array(response['data'][0]['embedding'])

def cosine_similarity(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

def find_matching_template(extracted_details):
    conn, cursor = connect_to_db()
    cursor.execute("SELECT templateName, keywords, docx_file FROM templates")
    templates = cursor.fetchall()
    conn.close()

    try:
        query_embedding = get_embedding(extracted_details)
        best_match = None
        highest_score = -1

        for templateName, keywords, docx_file in templates:
            try:
                combined_text = f"{templateName} {keywords}"
                template_embedding = get_embedding(combined_text)
                similarity = cosine_similarity(query_embedding, template_embedding)
                if similarity > highest_score:
                    highest_score = similarity
                    best_match = (templateName, docx_file)
            except:
                continue

        if highest_score >= 0.75:
            return (*best_match, [])

    except Exception as e:
        print(f"[Fallback to fuzzy] Embedding failed: {e}")

    best_match = None
    highest_score = 0
    for templateName, keywords, docx_file in templates:
        keyword_score = fuzz.partial_ratio(extracted_details.lower(), keywords.lower())
        name_score = fuzz.partial_ratio(extracted_details.lower(), templateName.lower())
        combined_score = max(keyword_score, name_score)
        if combined_score > highest_score:
            best_match = (templateName, docx_file)
            highest_score = combined_score

    if highest_score < 60:
        return ("No matching template found", "", templates)
    return (*best_match, [])

def extract_placeholders_from_doc(docx_file):
    with tempfile.NamedTemporaryFile(delete=False, suffix='.docx') as temp_file:
        temp_file.write(docx_file)
        temp_file_path = temp_file.name

    try:
        doc = Document(temp_file_path)
        placeholders = set()
        placeholder_pattern = r'<<([^>>]+)>>'

        for para in doc.paragraphs:
            matches = re.findall(placeholder_pattern, para.text)
            for match in matches:
                placeholders.add(match)

        os.remove(temp_file_path)
        return list(placeholders)
    except Exception as e:
        os.remove(temp_file_path)
        return []

def generate_application(template_name, user_data, template_placeholders, docx_file):
    with tempfile.NamedTemporaryFile(delete=False, suffix='.docx') as temp_file:
        temp_file.write(docx_file)
        temp_file_path = temp_file.name

    try:
        doc = Document(temp_file_path)

        for para in doc.paragraphs:
            for placeholder in template_placeholders:
                if placeholder in para.text:
                    para.text = para.text.replace(f"<<{placeholder}>>", user_data.get(placeholder, ""))

        generated_file_path = f"generated_{template_name}.docx"
        doc.save(generated_file_path)
        os.remove(temp_file_path)

        download_folder = "downloads"
        os.makedirs(download_folder, exist_ok=True)
        shutil.move(generated_file_path, os.path.join(download_folder, generated_file_path))

        return os.path.join(download_folder, generated_file_path)
    except Exception as e:
        os.remove(temp_file_path)
        return None

def read_docx_text(docx_path):
    try:
        doc = Document(docx_path)
        return "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
    except Exception as e:
        return "Could not preview document: " + str(e)

def regenerate_and_preview(section_prefix):
    template = st.session_state.get(f"{section_prefix}_template")
    docx_file = st.session_state.get(f"{section_prefix}_docx")
    placeholders = st.session_state.get(f"{section_prefix}_placeholders")
    if not (template and docx_file and placeholders):
        return

    user_data = {ph: st.session_state.get(f"{section_prefix}_input_{ph}", "") for ph in placeholders}
    missing_fields = [ph for ph in placeholders if not user_data.get(ph)]
    if missing_fields:
        st.warning(f"Please fill in the following fields: {', '.join(missing_fields)}")
        return

    path = generate_application(template, user_data, placeholders, docx_file)
    st.session_state[f"{section_prefix}_generated_file"] = path

session_keys = [
    'audio_legal_details', 'text_legal_details',
    'audio_template', 'text_template',
    'audio_docx', 'text_docx',
    'audio_placeholders', 'text_placeholders',
    'audio_manual_template_selection', 'text_manual_template_selection',
    'audio_manual_selection_enabled', 'text_manual_selection_enabled',
    'audio_all_templates', 'text_all_templates',
    'audio_generated_file', 'text_generated_file'
]

for key in session_keys:
    if key not in st.session_state:
        st.session_state[key] = None

selected_input_format = st.sidebar.radio("Select Input Format", ["Audio", "Text"])

# AUDIO SECTION
if selected_input_format == "Audio":
    st.subheader("Audio Format")
    audio_file = st.file_uploader("Upload an Audio File", type=["mp3", "wav"])

    if audio_file:
        st.write("Transcribing audio...")
        try:
            transcription = transcribe_audio(audio_file)
            st.subheader("Transcribed Text")
            st.write(transcription)

            edited = st.text_area("Edit Transcription if needed", transcription, height=100)
            if st.button("Extract Legal Details from Audio"):
                for key in [k for k in st.session_state if k.startswith("audio_") and not k.endswith("_input")]:
                    st.session_state[key] = None

                extracted = extract_legal_details(edited)
                st.session_state.audio_legal_details = extracted
                combined_input = f"{edited} {extracted}"
                template_name, docx_file, all_templates = find_matching_template(combined_input)

                if template_name != "No matching template found":
                    st.session_state.audio_template = template_name
                    st.session_state.audio_docx = docx_file
                    st.session_state.audio_placeholders = extract_placeholders_from_doc(docx_file)
                    st.session_state.audio_manual_selection_enabled = False
                else:
                    st.warning("No matching template found. Please select one manually:")
                    st.session_state.audio_manual_selection_enabled = True
                    st.session_state.audio_all_templates = {name: doc for name, _, doc in all_templates}
                    st.session_state.audio_manual_template_selection = list(
                        st.session_state.audio_all_templates.keys())[0]

        except Exception as e:
            st.error(f"Transcription Error: {e}")

    if st.session_state.audio_legal_details:
        st.subheader("Extracted Legal Details")
        st.write(st.session_state.audio_legal_details)

    # Ensure selected_template_name is initialized
    if st.session_state.get("audio_manual_selection_enabled", False):
        selected_template_name = st.session_state.get("audio_manual_template_selection", None)
        if selected_template_name:
            selected_template_name = st.selectbox(
                "Available Templates",
                list(st.session_state.audio_all_templates.keys()),
                index=list(st.session_state.audio_all_templates.keys()).index(selected_template_name),
                key="audio_template_select"
            )

            if selected_template_name != st.session_state.audio_template:
                st.session_state.audio_manual_template_selection = selected_template_name
                st.session_state.audio_template = selected_template_name
                st.session_state.audio_docx = st.session_state.audio_all_templates[selected_template_name]
                st.session_state.audio_placeholders = extract_placeholders_from_doc(
                    st.session_state.audio_docx
                )

    if st.session_state.audio_template:
        st.markdown(f"### Template Selected: *{st.session_state.audio_template}*")

    if st.session_state.audio_placeholders:
        st.subheader("Please fill the following details:")
        for placeholder in st.session_state.audio_placeholders:
            key = f"audio_input_{placeholder}"
            if key not in st.session_state:
                st.session_state[key] = ""
            label = f"Enter {placeholder} {'*' if not st.session_state[key] else ''}:"  # * indicates required
            st.text_input(
                label,
                value=st.session_state[key],
                key=key,
                on_change=regenerate_and_preview,
                args=("audio",)
            )

    st.markdown("Fill all the placeholders and then click enter to generate application")

if st.session_state.audio_generated_file:
    st.subheader("Generated Application")
    with st.expander("Preview Application"):
        preview_text = read_docx_text(st.session_state.audio_generated_file)
        st.text_area("Document Preview", preview_text, height=300)
        st.subheader("If you want to make any changes in the application simply change the placeholder value")
    with open(st.session_state.audio_generated_file, "rb") as f:
        st.download_button(
            "Download Application",
            f.read(),
            file_name=os.path.basename(st.session_state.audio_generated_file),
            key="audio_download_button"
        )

# ----------------------------

# TEXT SECTION
if selected_input_format == "Text":
    st.subheader("Textual Format")
    paragraph = st.text_area("Enter the legal paragraph", "", height=300)
    if st.button("Extract Legal Details"):
        for key in [k for k in st.session_state if k.startswith("text_") and not k.endswith("_input")]:
            st.session_state[key] = None

        if paragraph.strip():
            extracted = extract_legal_details(paragraph)
            st.session_state.text_legal_details = extracted
            combined_input = f"{paragraph} {extracted}"
            template_name, docx_file, all_templates = find_matching_template(combined_input)

            if template_name != "No matching template found":
                st.session_state.text_template = template_name
                st.session_state.text_docx = docx_file
                st.session_state.text_placeholders = extract_placeholders_from_doc(docx_file)
            else:
                st.warning("No matching template found. Please select one manually:")
                st.session_state.text_manual_selection_enabled = True
                st.session_state.text_all_templates = {name: doc for name, _, doc in all_templates}
                st.session_state.text_manual_template_selection = list(
                    st.session_state.text_all_templates.keys())[0]
        else:
            st.warning("Please enter text before extracting.")

        if st.session_state.text_legal_details:
            st.subheader("Extracted Legal Details")
            st.write(st.session_state.text_legal_details)

        # Ensure selected_template_name is initialized
        if st.session_state.get("text_manual_selection_enabled", False):
            selected_template_name = st.session_state.get("text_manual_template_selection", None)
            if selected_template_name:
                selected_template_name = st.selectbox(
                    "Available Templates",
                    list(st.session_state.text_all_templates.keys()),
                    index=list(st.session_state.text_all_templates.keys()).index(selected_template_name),
                    key="text_template_select"
                )

                if selected_template_name != st.session_state.text_template:
                    st.session_state.text_manual_template_selection = selected_template_name
                    st.session_state.text_template = selected_template_name
                    st.session_state.text_docx = st.session_state.text_all_templates[selected_template_name]
                    st.session_state.text_placeholders = extract_placeholders_from_doc(
                        st.session_state.text_docx
                    )

    if st.session_state.text_template:
        st.markdown(f"### Template Selected: *{st.session_state.text_template}*")

    if st.session_state.text_placeholders:
        st.subheader("Please fill the following details:")
        for placeholder in st.session_state.text_placeholders:
            key = f"text_input_{placeholder}"
            if key not in st.session_state:
                st.session_state[key] = ""
            label = f"Enter {placeholder} {'*' if not st.session_state[key] else ''}:"  # * indicates required
            st.text_input(
                label,
                value=st.session_state[key],
                key=key,
                on_change=regenerate_and_preview,
                args=("text",)
            )
        st.markdown("Fill all the placeholders and then click enter to generate application")

    if st.session_state.text_generated_file:
        st.subheader("Generated Application")
        with st.expander("Preview Application"):
            preview_text = read_docx_text(st.session_state.text_generated_file)
            st.text_area("Document Preview", preview_text, height=300)
            st.subheader("If you want to make any changes in the application simply change the placeholder value")
        with open(st.session_state.text_generated_file, "rb") as f:
            st.download_button(
                "Download Application",
                f.read(),
                file_name=os.path.basename(st.session_state.text_generated_file),
                key="text_download_button"
            )
