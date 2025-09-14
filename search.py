import sqlite3
import streamlit as st
import pandas as pd

# Function to search templates
def search_templates(query):
    conn = sqlite3.connect('user.db') 
    cursor = conn.cursor()
    cursor.execute("""
        SELECT templateId, templateName, keywords 
        FROM templates
        WHERE templateName LIKE ? OR keywords LIKE ?
    """, ('%' + query + '%', '%' + query + '%'))
    results = cursor.fetchall()
    conn.close()
    return results

# Function to fetch all templates
def get_all_templates():
    conn = sqlite3.connect('user.db')
    cursor = conn.cursor()
    cursor.execute("SELECT templateId, templateName, keywords FROM templates")
    results = cursor.fetchall()
    conn.close()
    return results


def main():
    st.subheader('Template Search')
    
    # Option to search templates
    search_query = st.text_input('Search for templates (by name or keywords):')
    if st.button('Search'):
        if search_query:
            search_results = search_templates(search_query)
            if search_results:
                df = pd.DataFrame(search_results, columns=['Template ID', 'Template Name', 'Keywords'])
                st.dataframe(df)  
            else:
                st.write("No templates found.")
        else:
            st.warning("Please enter a search term.")
    st.write("If you want to view all the templates click on the button below.")
    # Option to view all templates
    if st.button('View All Templates'):
        all_templates = get_all_templates()
        if all_templates:
            df = pd.DataFrame(all_templates, columns=['Template ID', 'Template Name', 'Keywords'])
            st.dataframe(df)  
        else:
            st.write("No templates available.")

if __name__ == '__main__':
    main()