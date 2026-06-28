"""
REPORTS MANAGEMENT MODULE - BRD/SRS BASED
=========================================

This module contains only the reports mentioned in the BRD/SRS document:
1. Doctor-wise appointment count
2. City-wise patient count
3. Revenue generated doctor-wise
4. Daily appointment summary

It uses Oracle Database through oracledb and the same connection style as the
other hospital management modules.
"""

import oracledb
from datetime import datetime



# Allow this module to run both from main.py and directly as a standalone file.
import os
import sys
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from config.db_connection import DB_USER, DB_PASSWORD, DB_DSN

# =========================
# BASIC HELPERS
# =========================
def get_connection():
    try:
        return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    except oracledb.DatabaseError as e:
        print("\nDatabase connection failed.")
        print(e)
        return None


def line(size=150):
    print("=" * size)


def small_line(size=150):
    print("-" * size)


def pause():
    input("\nPress Enter to continue...")


def clean(value):
    if value is None:
        return ""
    value = str(value).strip()
    if value.upper() in ("NA", "N/A", "NONE", "NULL"):
        return ""
    return value


def show_value(value):
    value = clean(value)
    return value if value else "-"


def format_amount(value):
    try:
        return f"{float(value or 0):.2f}"
    except (TypeError, ValueError):
        return "0.00"


def ask(message, allow_empty=False):
    value = input(message).strip()
    if value.lower() in ("back", "cancel", "exit"):
        return None
    if value == "" and not allow_empty:
        return ""
    return value


def ask_required(message):
    while True:
        value = ask(message)
        if value is None:
            return None
        if value != "":
            return value
        print("This field is required. Type back/cancel to return.")


def input_date(prompt):
    while True:
        value = ask(prompt)
        if value is None:
            return None
        try:
            datetime.strptime(value, "%d-%m-%Y")
            return value
        except ValueError:
            print("Invalid date format. Use DD-MM-YYYY.")


def today_date_string():
    return datetime.now().strftime("%d-%m-%Y")


# =========================
# TABLE / COLUMN HELPERS
# =========================
def table_exists(conn, table_name):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM USER_TABLES
        WHERE TABLE_NAME = UPPER(:table_name)
        """,
        {"table_name": table_name},
    )
    return cursor.fetchone()[0] > 0


def get_table_columns(conn, table_name):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM USER_TAB_COLUMNS
        WHERE TABLE_NAME = UPPER(:table_name)
        """,
        {"table_name": table_name},
    )
    return {row[0].upper() for row in cursor.fetchall()}


def pick_column(columns, *names):
    for name in names:
        if name.upper() in columns:
            return name.upper()
    return None


def billing_column_map(conn):
    if not table_exists(conn, "BILLING"):
        return {"table_exists": False, "all_columns": set()}

    columns = get_table_columns(conn, "BILLING")
    return {
        "table_exists": True,
        "bill_id": pick_column(columns, "BILL_ID"),
        "appointment_id": pick_column(columns, "APPOINTMENT_ID"),
        "bill_date": pick_column(columns, "BILL_DATE"),
        "consultation_fee": pick_column(columns, "CONSULTATION_FEE", "DOCTOR_FEE"),
        "medicine_charges": pick_column(columns, "MEDICINE_CHARGES", "MEDICINE_AMOUNT", "MEDICAL_CHARGES"),
        "lab_charges": pick_column(columns, "LAB_CHARGES", "TEST_CHARGES", "TEST_AMOUNT"),
        "other_charges": pick_column(columns, "OTHER_CHARGES", "OTHER_AMOUNT"),
        "discount": pick_column(columns, "DISCOUNT", "DISCOUNT_AMOUNT"),
        "total_amount": pick_column(columns, "TOTAL_AMOUNT", "BILL_AMOUNT"),
        "net_amount": pick_column(columns, "NET_AMOUNT", "FINAL_AMOUNT", "PAYABLE_AMOUNT"),
        "payment_status": pick_column(columns, "PAYMENT_STATUS", "STATUS"),
        "all_columns": columns,
    }


def bill_amount_expression(colmap, alias="b"):
    """Return the best SQL expression for revenue amount."""
    if colmap.get("net_amount"):
        return f"NVL({alias}.{colmap['net_amount']}, 0)"

    if colmap.get("total_amount"):
        return f"NVL({alias}.{colmap['total_amount']}, 0)"

    parts = []
    for key in ("consultation_fee", "medicine_charges", "lab_charges", "other_charges"):
        if colmap.get(key):
            parts.append(f"NVL({alias}.{colmap[key]}, 0)")

    if not parts:
        return "0"

    expr = " + ".join(parts)
    if colmap.get("discount"):
        expr = f"({expr}) - NVL({alias}.{colmap['discount']}, 0)"

    return f"({expr})"


# =========================
# REPORT 1: DOCTOR-WISE APPOINTMENT COUNT
# =========================
def doctor_wise_appointment_count(conn):
    cursor = conn.cursor()

    query = """
        SELECT
            d.DOCTOR_ID,
            d.DOCTOR_NAME,
            d.SPECIALIZATION,
            COUNT(a.APPOINTMENT_ID) AS TOTAL_APPOINTMENTS,
            SUM(CASE WHEN UPPER(a.STATUS) = 'BOOKED' THEN 1 ELSE 0 END) AS BOOKED_COUNT,
            SUM(CASE WHEN UPPER(a.STATUS) = 'COMPLETED' THEN 1 ELSE 0 END) AS COMPLETED_COUNT,
            SUM(CASE WHEN UPPER(a.STATUS) = 'CANCELLED' THEN 1 ELSE 0 END) AS CANCELLED_COUNT
        FROM DOCTOR_MASTER d
        LEFT JOIN APPOINTMENT a ON d.DOCTOR_ID = a.DOCTOR_ID
        GROUP BY d.DOCTOR_ID, d.DOCTOR_NAME, d.SPECIALIZATION
        ORDER BY d.DOCTOR_ID
    """

    try:
        cursor.execute(query)
        rows = cursor.fetchall()

        line(135)
        print("DOCTOR-WISE APPOINTMENT COUNT")
        line(135)
        print(
            f"{'Doctor ID':<12}{'Doctor Name':<25}{'Specialization':<25}"
            f"{'Total':<10}{'Booked':<10}{'Completed':<12}{'Cancelled':<12}"
        )
        small_line(135)

        if not rows:
            print("No appointment data found.")
        else:
            for row in rows:
                print(
                    f"{show_value(row[0]):<12}{show_value(row[1])[:24]:<25}{show_value(row[2])[:24]:<25}"
                    f"{row[3] or 0:<10}{row[4] or 0:<10}{row[5] or 0:<12}{row[6] or 0:<12}"
                )

        line(135)

    except oracledb.DatabaseError as e:
        print("\nError while generating doctor-wise appointment count:")
        print(e)


# =========================
# REPORT 2: CITY-WISE PATIENT COUNT
# =========================
def city_wise_patient_count(conn):
    cursor = conn.cursor()

    query = """
        SELECT
            NVL(CITY, 'Not Provided') AS CITY,
            COUNT(PATIENT_ID) AS PATIENT_COUNT
        FROM PATIENT_MASTER
        GROUP BY NVL(CITY, 'Not Provided')
        ORDER BY PATIENT_COUNT DESC, CITY
    """

    try:
        cursor.execute(query)
        rows = cursor.fetchall()

        line(80)
        print("CITY-WISE PATIENT COUNT")
        line(80)
        print(f"{'No':<6}{'City':<35}{'Patient Count':<15}")
        small_line(80)

        if not rows:
            print("No patient data found.")
        else:
            for i, row in enumerate(rows, start=1):
                print(f"{i:<6}{show_value(row[0])[:34]:<35}{row[1] or 0:<15}")

        line(80)

    except oracledb.DatabaseError as e:
        print("\nError while generating city-wise patient count:")
        print(e)


# =========================
# REPORT 3: REVENUE GENERATED DOCTOR-WISE
# =========================
def revenue_generated_doctor_wise(conn):
    colmap = billing_column_map(conn)

    if not colmap.get("table_exists"):
        print("\nBILLING table not found. Revenue report cannot be generated.")
        return

    if not colmap.get("bill_id") or not colmap.get("appointment_id"):
        print("\nBILLING table must have BILL_ID and APPOINTMENT_ID columns.")
        return

    amount_expr = bill_amount_expression(colmap, alias="b")

    if colmap.get("payment_status"):
        paid_expr = (
            f"SUM(CASE WHEN UPPER(b.{colmap['payment_status']}) = 'PAID' "
            f"THEN {amount_expr} ELSE 0 END) AS PAID_REVENUE"
        )
        unpaid_expr = (
            f"SUM(CASE WHEN UPPER(b.{colmap['payment_status']}) <> 'PAID' "
            f"OR b.{colmap['payment_status']} IS NULL THEN {amount_expr} ELSE 0 END) AS UNPAID_AMOUNT"
        )
    else:
        paid_expr = "0 AS PAID_REVENUE"
        unpaid_expr = "0 AS UNPAID_AMOUNT"

    query = f"""
        SELECT
            d.DOCTOR_ID,
            d.DOCTOR_NAME,
            d.SPECIALIZATION,
            COUNT(b.{colmap['bill_id']}) AS TOTAL_BILLS,
            SUM({amount_expr}) AS TOTAL_REVENUE,
            {paid_expr},
            {unpaid_expr}
        FROM DOCTOR_MASTER d
        JOIN APPOINTMENT a ON d.DOCTOR_ID = a.DOCTOR_ID
        JOIN BILLING b ON a.APPOINTMENT_ID = b.{colmap['appointment_id']}
        GROUP BY d.DOCTOR_ID, d.DOCTOR_NAME, d.SPECIALIZATION
        ORDER BY TOTAL_REVENUE DESC, d.DOCTOR_ID
    """

    cursor = conn.cursor()

    try:
        cursor.execute(query)
        rows = cursor.fetchall()

        line(135)
        print("REVENUE GENERATED DOCTOR-WISE")
        line(135)
        print(
            f"{'Doctor ID':<12}{'Doctor Name':<25}{'Specialization':<25}"
            f"{'Bills':<10}{'Total Revenue':<18}{'Paid Revenue':<18}{'Unpaid Amount':<18}"
        )
        small_line(135)

        if not rows:
            print("No billing revenue data found.")
        else:
            grand_total = 0
            grand_paid = 0
            grand_unpaid = 0

            for row in rows:
                total_revenue = float(row[4] or 0)
                paid_revenue = float(row[5] or 0)
                unpaid_amount = float(row[6] or 0)

                grand_total += total_revenue
                grand_paid += paid_revenue
                grand_unpaid += unpaid_amount

                print(
                    f"{show_value(row[0]):<12}{show_value(row[1])[:24]:<25}{show_value(row[2])[:24]:<25}"
                    f"{row[3] or 0:<10}{format_amount(total_revenue):<18}"
                    f"{format_amount(paid_revenue):<18}{format_amount(unpaid_amount):<18}"
                )

            small_line(135)
            print(
                f"{'GRAND TOTAL':<72}{'':<0}"
                f"{format_amount(grand_total):<18}{format_amount(grand_paid):<18}{format_amount(grand_unpaid):<18}"
            )

        line(135)

    except oracledb.DatabaseError as e:
        print("\nError while generating doctor-wise revenue report:")
        print(e)


# =========================
# REPORT 4: DAILY APPOINTMENT SUMMARY
# =========================
def daily_appointment_summary(conn):
    date_value = input_date("Enter Appointment Date (DD-MM-YYYY): ")
    if date_value is None:
        return

    cursor = conn.cursor()

    summary_query = """
        SELECT
            COUNT(APPOINTMENT_ID) AS TOTAL_APPOINTMENTS,
            SUM(CASE WHEN UPPER(STATUS) = 'BOOKED' THEN 1 ELSE 0 END) AS BOOKED_COUNT,
            SUM(CASE WHEN UPPER(STATUS) = 'COMPLETED' THEN 1 ELSE 0 END) AS COMPLETED_COUNT,
            SUM(CASE WHEN UPPER(STATUS) = 'CANCELLED' THEN 1 ELSE 0 END) AS CANCELLED_COUNT,
            COUNT(DISTINCT PATIENT_ID) AS TOTAL_PATIENTS,
            COUNT(DISTINCT DOCTOR_ID) AS TOTAL_DOCTORS
        FROM APPOINTMENT
        WHERE TRUNC(APPOINTMENT_DATE) = TO_DATE(:dt, 'DD-MM-YYYY')
    """

    details_query = """
        SELECT
            a.APPOINTMENT_ID,
            a.PATIENT_ID,
            p.PATIENT_NAME,
            p.PHONE,
            a.DOCTOR_ID,
            d.DOCTOR_NAME,
            d.SPECIALIZATION,
            a.APPOINTMENT_TIME,
            a.TOKEN_NO,
            a.STATUS
        FROM APPOINTMENT a
        JOIN PATIENT_MASTER p ON a.PATIENT_ID = p.PATIENT_ID
        JOIN DOCTOR_MASTER d ON a.DOCTOR_ID = d.DOCTOR_ID
        WHERE TRUNC(a.APPOINTMENT_DATE) = TO_DATE(:dt, 'DD-MM-YYYY')
        ORDER BY a.APPOINTMENT_TIME, a.TOKEN_NO, a.APPOINTMENT_ID
    """

    try:
        cursor.execute(summary_query, {"dt": date_value})
        summary = cursor.fetchone()

        cursor.execute(details_query, {"dt": date_value})
        rows = cursor.fetchall()

        line(150)
        print(f"DAILY APPOINTMENT SUMMARY - {date_value}")
        line(150)
        print(f"Total Appointments : {summary[0] or 0}")
        print(f"Booked             : {summary[1] or 0}")
        print(f"Completed          : {summary[2] or 0}")
        print(f"Cancelled          : {summary[3] or 0}")
        print(f"Total Patients     : {summary[4] or 0}")
        print(f"Total Doctors      : {summary[5] or 0}")
        small_line(150)

        print(
            f"{'No':<5}{'Appt ID':<10}{'Patient ID':<12}{'Patient Name':<22}{'Mobile':<14}"
            f"{'Doctor ID':<12}{'Doctor Name':<22}{'Specialization':<20}{'Time':<12}{'Token':<8}{'Status':<12}"
        )
        small_line(150)

        if not rows:
            print("No appointments found for this date.")
        else:
            for i, row in enumerate(rows, start=1):
                print(
                    f"{i:<5}{show_value(row[0]):<10}{show_value(row[1]):<12}{show_value(row[2])[:21]:<22}"
                    f"{show_value(row[3]):<14}{show_value(row[4]):<12}{show_value(row[5])[:21]:<22}"
                    f"{show_value(row[6])[:19]:<20}{show_value(row[7]):<12}{show_value(row[8]):<8}{show_value(row[9]):<12}"
                )

        line(150)

    except oracledb.DatabaseError as e:
        print("\nError while generating daily appointment summary:")
        print(e)


# =========================
# MAIN MENU
# =========================
def reports_management_menu():
    conn = get_connection()
    if conn is None:
        return

    try:
        while True:
            print("""
================ REPORTING MODULE ================
1. Doctor-wise Appointment Count
2. City-wise Patient Count
3. Revenue Generated Doctor-wise
4. Daily Appointment Summary
5. Back / Exit
==================================================
""")
            choice = ask("Enter choice: ")

            if choice is None or choice == "5":
                print("Back to Main Menu.")
                break

            elif choice == "1":
                doctor_wise_appointment_count(conn)
                pause()

            elif choice == "2":
                city_wise_patient_count(conn)
                pause()

            elif choice == "3":
                revenue_generated_doctor_wise(conn)
                pause()

            elif choice == "4":
                daily_appointment_summary(conn)
                pause()

            else:
                print("Invalid choice. Please try again.")

    finally:
        conn.close()


if __name__ == "__main__":
    reports_management_menu()
