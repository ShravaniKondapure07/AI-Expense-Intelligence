
from database.db_connection import get_connection

connection = get_connection()

if connection:
    print("MySQL Database Connected Successfully!")

    cursor = connection.cursor()
    cursor.execute("SELECT DATABASE()")

    result = cursor.fetchone()
    print("Connected Database:", result[0])

    cursor.close()
    connection.close()
else:
    print("Database Connection Failed!")
