import streamlit as st
import sqlite3 
import pandas as pd
import bcrypt

def create_database():
    conn = sqlite3.connect('user.db')  
    cursor = conn.cursor()
    # Create users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash BLOB NOT NULL
)
    """)
    # Create template table 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS templates (
        templateId INTEGER PRIMARY KEY AUTOINCREMENT,
        templateName TEXT NOT NULL,
        categoryId INTEGER,
        keywords TEXT,
        docx_file BLOB NOT NULL,
        created_by TEXT NOT NULL,
        FOREIGN KEY (categoryId) REFERENCES category (categoryId)
    )
    ''')
    #Create template category table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS category (
        categoryId INTEGER PRIMARY KEY AUTOINCREMENT,
        categoryName TEXT NOT NULL
    )
    ''')

    def insert_category(categoryname):
    # Check if the category already exists
        cursor.execute("SELECT * FROM category WHERE categoryName = ?", (categoryname,))
        if cursor.fetchone() is None:  # No rows returned means the category doesn't exist
            cursor.execute("INSERT INTO category (categoryName) VALUES (?)", (categoryname,))
    
    insert_category("Arrest Bail")
    insert_category("Other categories")
    conn.commit()
    conn.close()

create_database()

# Initialize session state
if "logged_in_user" not in st.session_state:
    st.session_state["logged_in_user"] = None

# Function to hash passwords
def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

# Function to check if the password matches the hash
def check_password(stored_hash, password):
    return bcrypt.checkpw(password.encode('utf-8'), stored_hash)

# Function to logout
def logout_user():
    st.session_state["logged_in_user"] = None

# Create a sidebar for navigation
if st.session_state["logged_in_user"]:
    st.sidebar.success(f"Logged in as {st.session_state['logged_in_user']}")
    if st.sidebar.button("Logout"):
        logout_user()
        st.rerun()
else:
    option = st.sidebar.radio("Choose an option", ["Login", "Register"])


    if option == "Register":
        # Registration form
         st.header("Please register to add or remove templates:")
         st.subheader("Create an Account")

         username = st.text_input("Username")
         password = st.text_input("Password", type="password")
         confirm_password = st.text_input("Confirm Password", type="password")
         if st.button("Register"):
            if not username or not password:
                st.warning("Username and password cannot be empty!")
            elif password != confirm_password:
               st.warning("Passwords do not match.")
            else:
             # Store the new user in the database
                conn = sqlite3.connect('user.db')
                cursor = conn.cursor()
                try:
                     hashed_password = hash_password(password)
                     cursor.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, hashed_password))
                     conn.commit()
                     st.success(f"User '{username}' registered successfully!")
                     conn.commit()
                except sqlite3.IntegrityError:
                 st.warning("Error: Username already exists! Try a different one.")
            

    elif option == "Login":
        # Login form
        st.header("Please login to add or remove templates:")
        st.subheader("Login to your Account")

        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.button("Login"):
            conn = sqlite3.connect('user.db')
            cursor = conn.cursor()
            cursor.execute("SELECT password_hash FROM users WHERE username = ?", (username,))
            result = cursor.fetchone()
            if result is None:
                st.warning("User not found! Please register first.")
            else:
                stored_hash = result[0]
                if bcrypt.checkpw(password.encode(), stored_hash):
                 st.success("Login successful!")
                 st.session_state["logged_in_user"] = username
                 st.rerun()
                 conn.commit()
                else:
                 st.warning("Incorrect password!")

# Function to insert data in the template table
def insert_template(templatename, categoryid, keywords, docx_file,created_by):
    conn = sqlite3.connect('user.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    INSERT INTO templates (templatename, categoryid, keywords, docx_file,created_by)
    VALUES (?, ?, ?, ?,?)
    ''', (templatename, categoryid, keywords, docx_file,created_by))
    
    conn.commit()
    conn.close()

# Function to edit data in the template table
def update_template(template_id, templatename, categoryid, keywords):
    conn = sqlite3.connect('user.db')
    cursor = conn.cursor()
    cursor.execute("""
    UPDATE templates
    SET templateName = ?, categoryId = ?, keywords = ?
    WHERE templateId = ? AND created_by = ?
    """, (templatename, categoryid, keywords, template_id, st.session_state["logged_in_user"]))
    conn.commit()

# Function to delete a template
def delete_template(template_id):
    conn = sqlite3.connect('user.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM templates WHERE templateId = ? AND created_by = ?", (template_id, st.session_state["logged_in_user"]))
    conn.commit()

def get_user_templates(username):
    conn = sqlite3.connect('user.db')
    cursor = conn.cursor()
    cursor.execute("SELECT templateId, templateName, categoryId, keywords FROM templates WHERE created_by = ?", (username,))
    return cursor.fetchall()
    conn.commit()

def main():
    if st.session_state["logged_in_user"]:
        st.header("Template Library Handler")
        conn = sqlite3.connect('user.db')
        cursor = conn.cursor()
        cursor.execute("SELECT categoryId, categoryName FROM category")
        results = cursor.fetchall()
        conn.close()
        if results:
            st.write("Please select category ID for your template accordingly")
            df = pd.DataFrame(results, columns=['Category ID', 'Category Name'])
            st.dataframe(df)  
        else:
            st.write("No categories available.")
        # Adding a new template
        with st.form(key="add_template_form"):
            st.subheader("Add New Template")
            templatename = st.text_input("Template Name")
            categoryid = st.number_input("Category ID", min_value=1)
            keywords = st.text_area("Keywords")
            docx_file = st.file_uploader("Upload Docx File", type=["docx"])
            submit_button = st.form_submit_button("Add Template")

            if submit_button:
                if docx_file is not None:
                    file_binary = docx_file.read()
                    insert_template(templatename, categoryid, keywords, file_binary, st.session_state["logged_in_user"])
                    st.success(f'Template "{templatename}" added successfully!')
                else:
                    st.error("Please upload a docx file.")
        conn = sqlite3.connect('user.db')
        cursor = conn.cursor()
        # Fetch user's templates
        user_templates = get_user_templates(st.session_state["logged_in_user"])
        if user_templates:
            st.subheader("Your Templates")
            df = pd.DataFrame(user_templates, columns=["ID", "Template Name", "Category ID", "Keywords"])
            st.dataframe(df)

            # Select template to edit/delete
            template_ids = [str(row[0]) for row in user_templates]
            selected_template = st.selectbox("Select a template to edit/delete", template_ids, key="template_select")

            if selected_template:
                selected_template_id = int(selected_template)
                selected_row = next(row for row in user_templates if row[0] == selected_template_id)

                with st.form(key="edit_template_form"):
                    st.subheader("Edit Template")
                    new_name = st.text_input("Template Name", value=selected_row[1])
                    new_category = st.number_input("Category ID", min_value=1, value=selected_row[2])
                    new_keywords = st.text_area("Keywords", value=selected_row[3])
                    update_button = st.form_submit_button("Update Template")
                # Update Button
                    if update_button:
                        update_template(selected_template_id, new_name, new_category, new_keywords)
                        st.success("Template updated successfully!")
                        st.rerun()

                # Delete Button
                if st.button("Delete Template", key=f"delete_{selected_template_id}"):
                    delete_template(selected_template_id)
                    st.success("Template deleted successfully!")
                    st.rerun()
            conn.commit()
            conn.commit()
        else:
            st.info("No templates found. Add some to get started!")

if __name__ == '__main__':
    main()

