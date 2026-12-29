import mysql.connector
import streamlit as st

def get_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="Shravani@123",
            database="expense_intelligence"
        )
        return connection

    except mysql.connector.Error as error:
        st.error(f"Database Connection Error: {error}")
        return None