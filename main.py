import streamlit as st


# Sidebar for page navigation
pages = {
    "Welcome Page": "welcomepage.py",
    "Template Handler": "template.py",
    "Template Finder": "search.py",
    "Application Generator": "app.py",
}   

# Title of the main page
st.title("Legal Application Generator")
st.write("Use the sidebar or navigation to switch between pages.")

# User selects a page from the sidebar
page_selection = st.sidebar.selectbox("Choose a page:", options=list(pages.keys()))

# Dynamically load the selected page
selected_page = pages[page_selection]
exec(open(selected_page).read())

