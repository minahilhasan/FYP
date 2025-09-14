import streamlit as st

def main():
   st.subheader("""
      Welcome to the Legal Application Generator Website. \n
      Here you can input the details of the case you are working on either in textual or audio form 
      and the website will automatically show you the placeholders of the respective template, fill them and generate an 
      application accordingly. To do so go on the 'Application Generator Page'.\n
      You can also add, edit or remove templates from the database of templates we already have on our website, to do so go on the 
      'Template Handler' page and register yourself on our webpage and if you want to search for the templates saved in our database go to the 'Template Finder' page.
          """)

if __name__ == '__main__':
    main()