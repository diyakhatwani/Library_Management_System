import mysql.connector
from mysql.connector import Error

def connect_db():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="library_management",
            port=3306
        )

        if connection.is_connected():
            print("Database Connected Successfully!")
            return connection

    except Error as e:
        print("Database Connection Failed:", e)
        return None