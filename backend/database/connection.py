"""
SAP database connection only.
Connects to sap_agent_db on Azure SQL.
"""
import os
import pyodbc

CONNECTION_STRING = os.environ["AZURE_SQL_CONNECTION_STRING"]

def get_connection() -> pyodbc.Connection:
    conn = pyodbc.connect(CONNECTION_STRING)
    conn.autocommit = False
    return conn
