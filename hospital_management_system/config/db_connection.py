"""Oracle database connection settings for the Hospital Management System.

This project intentionally keeps the DB details in this Python file because the
project owner requested a no-.env setup. For a public GitHub repository, replace
these values before pushing.
"""

import oracledb

DB_USER = "team40_shekar"
DB_PASSWORD = "team40_shekar"
DB_DSN = "ec2-3-111-0-185.ap-south-1.compute.amazonaws.com:1521/orcl"


def get_connection():
    """Create and return an Oracle database connection."""
    try:
        return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    except oracledb.DatabaseError as exc:
        print("\nDatabase connection failed.")
        print("Please check DB_USER, DB_PASSWORD, DB_DSN, network, and Oracle service status.")
        print(exc)
        return None
