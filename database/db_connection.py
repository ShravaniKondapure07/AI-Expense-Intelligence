import os
import mysql.connector
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME", "expense_intelligence")
        )

        return connection

    except mysql.connector.Error as error:
        st.error(f"Database Connection Error: {error}")
        return None