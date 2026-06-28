"""
FILE IMPORT / EXPORT MODULE - BRD/SRS BASED
===========================================

This module contains only the File Import / Export requirements mentioned
in the BRD/SRS document:
1. Import patient data from CSV
2. Export patient data to JSON
3. Generate daily operational TXT reports

It uses Oracle Database through oracledb and follows the same standalone
menu-driven style as the other hospital management modules.
"""

import csv
import json
import os
from datetime import datetime

import oracledb



# Allow this module to run both from main.py and directly as a standalone file.
import os
import sys
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from config.db_connection import DB_USER, DB_PASSWORD, DB_DSN

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "file_outputs")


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


def line(size=130):
    print("=" * size)


def small_line(size=130):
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


def ask_optional_path(message, default_path):
    value = ask(message, allow_empty=True)
    if value is None:
        return None
    return value if value else default_path


def ensure_output_dir():
    os.makedirs(OUTPUT_DIR, exist_ok=True)


def timestamp_string():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def today_ddmmyyyy():
    return datetime.now().strftime("%d-%m-%Y")


def parse_date_for_oracle(value):
    """Return date string in DD-MM-YYYY format or None."""
    value = clean(value)
    if not value:
        return None

    accepted_formats = ["%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"]
    for fmt in accepted_formats:
        try:
            return datetime.strptime(value, fmt).strftime("%d-%m-%Y")
        except ValueError:
            pass
    return None


def input_date_or_today(prompt):
    while True:
        value = ask(prompt, allow_empty=True)
        if value is None:
            return None
        if value == "":
            return today_ddmmyyyy()
        parsed = parse_date_for_oracle(value)
        if parsed:
            return parsed
        print("Invalid date format. Use DD-MM-YYYY or press Enter for today.")


def format_date(value):
    if value is None:
        return "-"
    if hasattr(value, "strftime"):
        return value.strftime("%d-%m-%Y")
    return str(value)


def format_amount(value):
    try:
        return f"{float(value or 0):.2f}"
    except (TypeError, ValueError):
        return "0.00"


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


def patient_column_map(conn):
    columns = get_table_columns(conn, "PATIENT_MASTER")
    return {
        "patient_id": pick_column(columns, "PATIENT_ID"),
        "patient_name": pick_column(columns, "PATIENT_NAME", "NAME"),
        "age": pick_column(columns, "AGE"),
        "gender": pick_column(columns, "GENDER"),
        "phone": pick_column(columns, "PHONE", "MOBILE", "MOBILE_NO", "PATIENT_MOBILE"),
        "email": pick_column(columns, "EMAIL", "EMAIL_ID"),
        "address": pick_column(columns, "ADDRESS"),
        "city": pick_column(columns, "CITY"),
        "blood_group": pick_column(columns, "BLOOD_GROUP", "BLOODGROUP"),
        "emergency_contact": pick_column(columns, "EMERGENCY_CONTACT", "EMERGENCY_PHONE"),
        "registration_date": pick_column(columns, "REGISTRATION_DATE", "REGISTERED_DATE"),
        "all_columns": columns,
    }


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
        "payment_date": pick_column(columns, "PAYMENT_DATE"),
        "all_columns": columns,
    }


def bill_amount_expression(colmap, alias="b"):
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
# ID GENERATION
# =========================
def generate_patient_id(conn):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT NVL(MAX(TO_NUMBER(SUBSTR(PATIENT_ID, 2))), 0) + 1
        FROM PATIENT_MASTER
        WHERE REGEXP_LIKE(PATIENT_ID, '^P[0-9]+$')
        """
    )
    return "P" + str(int(cursor.fetchone()[0])).zfill(3)


# =========================
# CSV IMPORT HELPERS
# =========================
def normalize_header(header):
    return clean(header).lower().replace(" ", "_").replace("-", "_")


def get_csv_value(row, *possible_names):
    for name in possible_names:
        key = normalize_header(name)
        if key in row:
            return clean(row[key])
    return ""


def read_csv_rows(file_path):
    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            return []

        rows = []
        for row in reader:
            normalized_row = {normalize_header(k): v for k, v in row.items()}
            rows.append(normalized_row)
        return rows


def patient_id_exists(conn, patient_id):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM PATIENT_MASTER
        WHERE UPPER(PATIENT_ID) = UPPER(:patient_id)
        """,
        {"patient_id": patient_id},
    )
    return cursor.fetchone()[0] > 0


def phone_exists(conn, phone):
    if not phone:
        return False
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM PATIENT_MASTER
        WHERE PHONE = :phone
        """,
        {"phone": phone},
    )
    return cursor.fetchone()[0] > 0


def to_number_or_none(value):
    value = clean(value)
    if not value:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def build_patient_data_from_csv_row(conn, row, colmap):
    csv_patient_id = get_csv_value(row, "PATIENT_ID", "PATIENT ID", "ID")

    data = {
        "patient_id": csv_patient_id or generate_patient_id(conn),
        "patient_name": get_csv_value(row, "PATIENT_NAME", "PATIENT NAME", "NAME"),
        "age": to_number_or_none(get_csv_value(row, "AGE")),
        "gender": get_csv_value(row, "GENDER"),
        "phone": get_csv_value(row, "PHONE", "MOBILE", "MOBILE_NO", "PATIENT_MOBILE", "MOBILE NUMBER"),
        "email": get_csv_value(row, "EMAIL", "EMAIL_ID", "MAIL"),
        "address": get_csv_value(row, "ADDRESS"),
        "city": get_csv_value(row, "CITY"),
        "blood_group": get_csv_value(row, "BLOOD_GROUP", "BLOOD GROUP", "BLOODGROUP"),
        "emergency_contact": get_csv_value(row, "EMERGENCY_CONTACT", "EMERGENCY CONTACT", "EMERGENCY_PHONE"),
        "registration_date": parse_date_for_oracle(get_csv_value(row, "REGISTRATION_DATE", "REGISTRATION DATE", "REGISTERED_DATE")),
    }

    # Keep only values whose columns actually exist in PATIENT_MASTER.
    final_data = {}
    for key, value in data.items():
        if colmap.get(key):
            final_data[key] = value

    return final_data


def validate_patient_import_data(data, row_no):
    errors = []

    if not clean(data.get("patient_id")):
        errors.append("patient_id missing")

    if "patient_name" in data and not clean(data.get("patient_name")):
        errors.append("patient_name missing")

    if "phone" in data and not clean(data.get("phone")):
        errors.append("phone/mobile missing")

    if "age" in data and data.get("age") is None:
        # Age is optional in your flow, so missing age is allowed.
        pass

    return errors


def insert_patient(conn, data, colmap):
    cursor = conn.cursor()

    columns = []
    values = []
    params = {}

    for key, value in data.items():
        column = colmap.get(key)
        if not column:
            continue

        columns.append(column)

        if key == "registration_date":
            if value:
                values.append(f"TO_DATE(:{key}, 'DD-MM-YYYY')")
                params[key] = value
            else:
                values.append("SYSDATE")
        else:
            values.append(f":{key}")
            params[key] = value if clean(value) else None

    query = f"""
        INSERT INTO PATIENT_MASTER ({', '.join(columns)})
        VALUES ({', '.join(values)})
    """

    cursor.execute(query, params)


# =========================
# OPTION 1: IMPORT PATIENT CSV
# =========================
def import_patient_csv(conn):
    line()
    print("IMPORT PATIENT DATA FROM CSV")
    line()
    print("CSV supported columns:")
    print("PATIENT_ID(optional), PATIENT_NAME, AGE(optional), GENDER, PHONE, EMAIL(optional),")
    print("ADDRESS, CITY, BLOOD_GROUP(optional), EMERGENCY_CONTACT, REGISTRATION_DATE(optional)")
    print("Type back/cancel to return.")
    small_line()

    if not table_exists(conn, "PATIENT_MASTER"):
        print("\nPATIENT_MASTER table not found.")
        return

    file_path = ask_required("Enter CSV file path: ")
    if file_path is None:
        return

    file_path = file_path.strip('"')

    if not os.path.exists(file_path):
        print("\nFile not found. Please check the file path.")
        return

    if not file_path.lower().endswith(".csv"):
        print("\nInvalid file type. Please select a .csv file.")
        return

    colmap = patient_column_map(conn)
    if not colmap.get("patient_id"):
        print("\nPATIENT_ID column not found in PATIENT_MASTER table.")
        return

    try:
        rows = read_csv_rows(file_path)
    except OSError as e:
        print("\nUnable to read CSV file.")
        print(e)
        return

    if not rows:
        print("\nCSV file is empty or headers are missing.")
        return

    inserted_count = 0
    skipped_count = 0
    error_count = 0
    skipped_messages = []
    error_messages = []

    cursor = conn.cursor()

    for index, row in enumerate(rows, start=2):  # row 1 is header
        try:
            cursor.execute("SAVEPOINT patient_import_row")

            data = build_patient_data_from_csv_row(conn, row, colmap)
            errors = validate_patient_import_data(data, index)

            if errors:
                skipped_count += 1
                skipped_messages.append(f"Row {index}: skipped - {', '.join(errors)}")
                continue

            patient_id = clean(data.get("patient_id"))
            phone = clean(data.get("phone"))

            if patient_id_exists(conn, patient_id):
                skipped_count += 1
                skipped_messages.append(f"Row {index}: skipped - patient ID {patient_id} already exists")
                continue

            if phone and phone_exists(conn, phone):
                skipped_count += 1
                skipped_messages.append(f"Row {index}: skipped - phone/mobile {phone} already exists")
                continue

            insert_patient(conn, data, colmap)
            inserted_count += 1

        except oracledb.DatabaseError as e:
            error_count += 1
            cursor.execute("ROLLBACK TO patient_import_row")
            error_messages.append(f"Row {index}: error - {e}")

    conn.commit()

    print("\nCSV import completed.")
    line(80)
    print(f"Inserted rows : {inserted_count}")
    print(f"Skipped rows  : {skipped_count}")
    print(f"Error rows    : {error_count}")
    line(80)

    if skipped_messages:
        print("\nSkipped details:")
        for message in skipped_messages[:20]:
            print("-", message)
        if len(skipped_messages) > 20:
            print(f"...and {len(skipped_messages) - 20} more skipped rows.")

    if error_messages:
        print("\nError details:")
        for message in error_messages[:10]:
            print("-", message)
        if len(error_messages) > 10:
            print(f"...and {len(error_messages) - 10} more error rows.")


# =========================
# OPTION 2: EXPORT PATIENT JSON
# =========================
def export_patient_json(conn):
    line()
    print("EXPORT PATIENT DATA TO JSON")
    line()

    if not table_exists(conn, "PATIENT_MASTER"):
        print("\nPATIENT_MASTER table not found.")
        return

    ensure_output_dir()
    default_path = os.path.join(OUTPUT_DIR, f"patient_export_{timestamp_string()}.json")
    output_path = ask_optional_path(
        f"Enter output JSON path or press Enter for default [{default_path}]: ",
        default_path,
    )
    if output_path is None:
        return

    output_path = output_path.strip('"')

    try:
        output_folder = os.path.dirname(output_path)
        if output_folder:
            os.makedirs(output_folder, exist_ok=True)

        cursor = conn.cursor()
        cursor.execute("SELECT * FROM PATIENT_MASTER ORDER BY PATIENT_ID")

        columns = [desc[0].lower() for desc in cursor.description]
        rows = cursor.fetchall()

        data = []
        for row in rows:
            record = {}
            for column, value in zip(columns, row):
                if hasattr(value, "strftime"):
                    record[column] = value.strftime("%d-%m-%Y")
                else:
                    record[column] = value
            data.append(record)

        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)

        print("\nPatient data exported successfully.")
        print(f"Total records : {len(data)}")
        print(f"File path     : {output_path}")

    except (OSError, oracledb.DatabaseError) as e:
        print("\nError while exporting patient data to JSON:")
        print(e)


# =========================
# DAILY TXT REPORT HELPERS
# =========================
def fetch_single_row(conn, query, params=None):
    cursor = conn.cursor()
    cursor.execute(query, params or {})
    return cursor.fetchone()


def fetch_rows(conn, query, params=None):
    cursor = conn.cursor()
    cursor.execute(query, params or {})
    return cursor.fetchall()


def append_appointment_summary(conn, report_lines, date_value):
    report_lines.append("DAILY APPOINTMENT SUMMARY")
    report_lines.append("-" * 60)

    if not table_exists(conn, "APPOINTMENT"):
        report_lines.append("APPOINTMENT table not found.")
        report_lines.append("")
        return

    row = fetch_single_row(
        conn,
        """
        SELECT
            COUNT(APPOINTMENT_ID) AS TOTAL_APPOINTMENTS,
            SUM(CASE WHEN UPPER(STATUS) = 'BOOKED' THEN 1 ELSE 0 END) AS BOOKED_COUNT,
            SUM(CASE WHEN UPPER(STATUS) = 'COMPLETED' THEN 1 ELSE 0 END) AS COMPLETED_COUNT,
            SUM(CASE WHEN UPPER(STATUS) = 'CANCELLED' THEN 1 ELSE 0 END) AS CANCELLED_COUNT
        FROM APPOINTMENT
        WHERE TRUNC(APPOINTMENT_DATE) = TO_DATE(:report_date, 'DD-MM-YYYY')
        """,
        {"report_date": date_value},
    )

    report_lines.append(f"Total Appointments : {row[0] or 0}")
    report_lines.append(f"Booked             : {row[1] or 0}")
    report_lines.append(f"Completed          : {row[2] or 0}")
    report_lines.append(f"Cancelled          : {row[3] or 0}")
    report_lines.append("")


def append_doctor_wise_daily_appointments(conn, report_lines, date_value):
    report_lines.append("DOCTOR-WISE APPOINTMENTS")
    report_lines.append("-" * 60)

    if not table_exists(conn, "APPOINTMENT") or not table_exists(conn, "DOCTOR_MASTER"):
        report_lines.append("Required table not found.")
        report_lines.append("")
        return

    rows = fetch_rows(
        conn,
        """
        SELECT
            d.DOCTOR_ID,
            d.DOCTOR_NAME,
            d.SPECIALIZATION,
            COUNT(a.APPOINTMENT_ID) AS TOTAL_APPOINTMENTS
        FROM DOCTOR_MASTER d
        LEFT JOIN APPOINTMENT a
            ON d.DOCTOR_ID = a.DOCTOR_ID
           AND TRUNC(a.APPOINTMENT_DATE) = TO_DATE(:report_date, 'DD-MM-YYYY')
        GROUP BY d.DOCTOR_ID, d.DOCTOR_NAME, d.SPECIALIZATION
        ORDER BY d.DOCTOR_ID
        """,
        {"report_date": date_value},
    )

    if not rows:
        report_lines.append("No doctor-wise appointment data found.")
    else:
        report_lines.append(f"{'Doctor ID':<12}{'Doctor Name':<25}{'Specialization':<25}{'Count':<8}")
        for row in rows:
            report_lines.append(
                f"{show_value(row[0]):<12}{show_value(row[1])[:24]:<25}"
                f"{show_value(row[2])[:24]:<25}{row[3] or 0:<8}"
            )
    report_lines.append("")


def append_consultation_summary(conn, report_lines, date_value):
    report_lines.append("CONSULTATION SUMMARY")
    report_lines.append("-" * 60)

    if not table_exists(conn, "CONSULTATION"):
        report_lines.append("CONSULTATION table not found.")
        report_lines.append("")
        return

    rows = fetch_rows(
        conn,
        """
        SELECT NVL(CONSULTATION_STATUS, 'Not Updated') AS STATUS, COUNT(*) AS TOTAL
        FROM CONSULTATION
        WHERE TRUNC(CONSULTATION_DATE) = TO_DATE(:report_date, 'DD-MM-YYYY')
        GROUP BY NVL(CONSULTATION_STATUS, 'Not Updated')
        ORDER BY STATUS
        """,
        {"report_date": date_value},
    )

    if not rows:
        report_lines.append("No consultation data found.")
    else:
        for status, total in rows:
            report_lines.append(f"{show_value(status):<25}: {total}")
    report_lines.append("")


def append_patient_registration_summary(conn, report_lines, date_value):
    report_lines.append("PATIENT REGISTRATION SUMMARY")
    report_lines.append("-" * 60)

    if not table_exists(conn, "PATIENT_MASTER"):
        report_lines.append("PATIENT_MASTER table not found.")
        report_lines.append("")
        return

    colmap = patient_column_map(conn)
    if not colmap.get("registration_date"):
        report_lines.append("REGISTRATION_DATE column not found.")
        report_lines.append("")
        return

    city_col = colmap.get("city") or "NULL"
    query = f"""
        SELECT NVL({city_col}, 'Not Provided') AS CITY, COUNT(*) AS TOTAL_PATIENTS
        FROM PATIENT_MASTER
        WHERE TRUNC({colmap['registration_date']}) = TO_DATE(:report_date, 'DD-MM-YYYY')
        GROUP BY NVL({city_col}, 'Not Provided')
        ORDER BY TOTAL_PATIENTS DESC, CITY
    """

    rows = fetch_rows(conn, query, {"report_date": date_value})

    if not rows:
        report_lines.append("No new patient registrations found.")
    else:
        report_lines.append(f"{'City':<30}{'New Patients':<15}")
        for city, total in rows:
            report_lines.append(f"{show_value(city)[:29]:<30}{total:<15}")
    report_lines.append("")


def append_billing_summary(conn, report_lines, date_value):
    report_lines.append("BILLING SUMMARY")
    report_lines.append("-" * 60)

    colmap = billing_column_map(conn)
    if not colmap.get("table_exists"):
        report_lines.append("BILLING table not found.")
        report_lines.append("")
        return

    bill_date_col = colmap.get("bill_date") or colmap.get("payment_date")
    if not bill_date_col:
        report_lines.append("BILL_DATE/PAYMENT_DATE column not found.")
        report_lines.append("")
        return

    amount_expr = bill_amount_expression(colmap, "b")
    status_col = colmap.get("payment_status")

    if status_col:
        query = f"""
            SELECT
                COUNT(*) AS TOTAL_BILLS,
                SUM({amount_expr}) AS TOTAL_REVENUE,
                SUM(CASE WHEN UPPER(b.{status_col}) = 'PAID' THEN 1 ELSE 0 END) AS PAID_BILLS,
                SUM(CASE WHEN UPPER(b.{status_col}) = 'UNPAID' THEN 1 ELSE 0 END) AS UNPAID_BILLS
            FROM BILLING b
            WHERE TRUNC(b.{bill_date_col}) = TO_DATE(:report_date, 'DD-MM-YYYY')
        """
    else:
        query = f"""
            SELECT
                COUNT(*) AS TOTAL_BILLS,
                SUM({amount_expr}) AS TOTAL_REVENUE,
                0 AS PAID_BILLS,
                0 AS UNPAID_BILLS
            FROM BILLING b
            WHERE TRUNC(b.{bill_date_col}) = TO_DATE(:report_date, 'DD-MM-YYYY')
        """

    row = fetch_single_row(conn, query, {"report_date": date_value})

    report_lines.append(f"Total Bills     : {row[0] or 0}")
    report_lines.append(f"Paid Bills      : {row[2] or 0}")
    report_lines.append(f"Unpaid Bills    : {row[3] or 0}")
    report_lines.append(f"Total Revenue   : {format_amount(row[1])}")
    report_lines.append("")


def build_daily_operational_report(conn, date_value):
    report_lines = []
    report_lines.append("HEALTHCARE PATIENT APPOINTMENT & BILLING MANAGEMENT SYSTEM")
    report_lines.append("DAILY OPERATIONAL REPORT")
    report_lines.append("=" * 80)
    report_lines.append(f"Report Date  : {date_value}")
    report_lines.append(f"Generated On : {datetime.now().strftime('%d-%m-%Y %I:%M %p')}")
    report_lines.append("=" * 80)
    report_lines.append("")

    append_appointment_summary(conn, report_lines, date_value)
    append_doctor_wise_daily_appointments(conn, report_lines, date_value)
    append_consultation_summary(conn, report_lines, date_value)
    append_patient_registration_summary(conn, report_lines, date_value)
    append_billing_summary(conn, report_lines, date_value)

    report_lines.append("=" * 80)
    report_lines.append("End of Report")
    report_lines.append("=" * 80)

    return "\n".join(report_lines)


# =========================
# OPTION 3: GENERATE DAILY TXT REPORT
# =========================
def generate_daily_txt_report(conn):
    line()
    print("GENERATE DAILY OPERATIONAL TXT REPORT")
    line()
    print("Press Enter for today's date. Type back/cancel to return.")

    date_value = input_date_or_today("Enter report date (DD-MM-YYYY): ")
    if date_value is None:
        return

    ensure_output_dir()
    file_date = datetime.strptime(date_value, "%d-%m-%Y").strftime("%Y%m%d")
    default_path = os.path.join(OUTPUT_DIR, f"daily_operational_report_{file_date}_{timestamp_string()}.txt")

    output_path = ask_optional_path(
        f"Enter output TXT path or press Enter for default [{default_path}]: ",
        default_path,
    )
    if output_path is None:
        return

    output_path = output_path.strip('"')

    try:
        output_folder = os.path.dirname(output_path)
        if output_folder:
            os.makedirs(output_folder, exist_ok=True)

        report_text = build_daily_operational_report(conn, date_value)

        with open(output_path, "w", encoding="utf-8") as file:
            file.write(report_text)

        print("\nDaily operational TXT report generated successfully.")
        print(f"Report date : {date_value}")
        print(f"File path   : {output_path}")

    except (OSError, oracledb.DatabaseError) as e:
        print("\nError while generating daily operational TXT report:")
        print(e)


# =========================
# MAIN MENU
# =========================
def import_export_menu():
    conn = get_connection()
    if conn is None:
        return

    try:
        while True:
            print("""
================ FILE IMPORT / EXPORT MODULE ================
1. Import Patient Data From CSV
2. Export Patient Data To JSON
3. Generate Daily Operational TXT Report
4. Back / Exit
==============================================================
""")
            choice = ask("Enter choice: ")

            if choice is None or choice == "4":
                print("Back to Main Menu.")
                break

            elif choice == "1":
                import_patient_csv(conn)
                pause()

            elif choice == "2":
                export_patient_json(conn)
                pause()

            elif choice == "3":
                generate_daily_txt_report(conn)
                pause()

            else:
                print("Invalid choice. Please try again.")

    finally:
        conn.close()


if __name__ == "__main__":
    import_export_menu()
