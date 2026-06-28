
"""
CONSULTATION MANAGEMENT MODULE - CLEAN DOCTOR FLOW
==================================================

Fixed flow:
1. Today Consultations
2. Doctor Consultation Entry
   - Enter Doctor ID
   - Show today's patients for that doctor
   - Select by number OR Consultation ID
   - Doctor enters Symptoms, Diagnosis, Prescription, Notes, Follow-up
   - Save consultation
   - Appointment status becomes Completed
3. Update Consultation Record
4. View by Date / Completed / Pending

This version avoids showing NA values while doctor is entering consultation.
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
    if value.upper() in ("NA", "N/A", "NONE", "NULL", "CONSULTATION NOT YET UPDATED"):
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


def ask_yes_no(message):
    while True:
        value = ask(message)
        if value is None:
            return None
        value = value.lower()
        if value in ("yes", "y"):
            return True
        if value in ("no", "n"):
            return False
        print("Please enter yes/no or y/n.")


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


def input_follow_up_date(prompt):
    while True:
        value = ask(prompt, allow_empty=True)
        if value is None:
            return None
        if value == "" or value.upper() == "NA":
            return None
        try:
            datetime.strptime(value, "%d-%m-%Y")
            return value
        except ValueError:
            print("Invalid date format. Use DD-MM-YYYY or press Enter for no follow-up.")


# =========================
# AUTO SYNC
# =========================
def generate_consultation_id(conn):
    cursor = conn.cursor()
    cursor.execute("""
        SELECT NVL(MAX(TO_NUMBER(SUBSTR(CONSULTATION_ID, 2))), 0) + 1
        FROM CONSULTATION
        WHERE REGEXP_LIKE(CONSULTATION_ID, '^C[0-9]+$')
    """)
    return "C" + str(int(cursor.fetchone()[0])).zfill(3)


def auto_create_pending_consultations(conn):
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT a.APPOINTMENT_ID, a.APPOINTMENT_DATE, a.TOKEN_NO
            FROM APPOINTMENT a
            WHERE UPPER(a.STATUS) = 'BOOKED'
              AND NOT EXISTS (
                    SELECT 1
                    FROM CONSULTATION c
                    WHERE c.APPOINTMENT_ID = a.APPOINTMENT_ID
              )
            ORDER BY a.APPOINTMENT_DATE, a.TOKEN_NO
        """)
        appointments = cursor.fetchall()

        for appointment_id, appointment_date, token_no in appointments:
            consultation_id = generate_consultation_id(conn)

            cursor.execute("""
                INSERT INTO CONSULTATION
                (
                    CONSULTATION_ID,
                    APPOINTMENT_ID,
                    CONSULTATION_DATE,
                    SYMPTOMS,
                    DIAGNOSIS,
                    PRESCRIPTION,
                    FOLLOW_UP_DATE,
                    CONSULTATION_STATUS,
                    DOCTOR_NOTES,
                    TOKEN_NO
                )
                VALUES
                (
                    :cid,
                    :aid,
                    :cdate,
                    NULL,
                    NULL,
                    NULL,
                    NULL,
                    'Pending',
                    NULL,
                    :token
                )
            """, {
                "cid": consultation_id,
                "aid": appointment_id,
                "cdate": appointment_date,
                "token": token_no
            })

        conn.commit()

    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nError while creating pending consultation records:")
        print(e)


def delete_cancelled_consultations(conn):
    cursor = conn.cursor()

    try:
        cursor.execute("""
            DELETE FROM CONSULTATION c
            WHERE EXISTS (
                SELECT 1
                FROM APPOINTMENT a
                WHERE a.APPOINTMENT_ID = c.APPOINTMENT_ID
                  AND UPPER(a.STATUS) = 'CANCELLED'
            )
        """)
        conn.commit()

    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nError while deleting cancelled consultation records:")
        print(e)


def auto_sync(conn):
    auto_create_pending_consultations(conn)
    delete_cancelled_consultations(conn)


# =========================
# FETCH DATA
# =========================
def fetch_consultations(conn, where_clause="", params=None):
    cursor = conn.cursor()
    params = params or {}

    query = f"""
        SELECT
            c.CONSULTATION_ID,
            c.APPOINTMENT_ID,
            a.PATIENT_ID,
            p.PATIENT_NAME,
            p.PHONE,
            a.DOCTOR_ID,
            d.DOCTOR_NAME,
            d.SPECIALIZATION,
            c.CONSULTATION_DATE,
            a.APPOINTMENT_TIME,
            c.TOKEN_NO,
            a.REASON_FOR_VISIT,
            c.SYMPTOMS,
            c.DIAGNOSIS,
            c.PRESCRIPTION,
            c.DOCTOR_NOTES,
            TO_CHAR(c.FOLLOW_UP_DATE, 'DD-MM-YYYY'),
            c.CONSULTATION_STATUS,
            a.STATUS
        FROM CONSULTATION c
        JOIN APPOINTMENT a ON c.APPOINTMENT_ID = a.APPOINTMENT_ID
        JOIN PATIENT_MASTER p ON a.PATIENT_ID = p.PATIENT_ID
        JOIN DOCTOR_MASTER d ON a.DOCTOR_ID = d.DOCTOR_ID
        {where_clause}
        ORDER BY c.CONSULTATION_DATE, a.DOCTOR_ID, c.TOKEN_NO
    """

    cursor.execute(query, params)
    return cursor.fetchall()


def get_doctor(conn, doctor_id):
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION
        FROM DOCTOR_MASTER
        WHERE UPPER(DOCTOR_ID) = UPPER(:did)
    """, {"did": doctor_id})
    return cursor.fetchone()


# =========================
# DISPLAY
# =========================
def format_date(value):
    if value is None:
        return "-"
    if hasattr(value, "strftime"):
        return value.strftime("%d-%m-%Y")
    return str(value)


def print_patient_list(rows):
    if not rows:
        print("\nNo patient consultation records found.")
        return

    line(150)
    print("PATIENT CONSULTATION LIST")
    line(150)
    print(
        f"{'No':<5}{'CID':<8}{'APPT':<8}{'PAT_ID':<8}{'PATIENT':<20}{'MOBILE':<13}"
        f"{'DOCTOR':<20}{'DATE':<12}{'TIME':<10}{'TOKEN':<7}{'REASON':<25}{'STATUS':<12}"
    )
    small_line(150)

    for i, r in enumerate(rows, start=1):
        print(
            f"{i:<5}{r[0]:<8}{r[1]:<8}{r[2]:<8}{show_value(r[3])[:19]:<20}{show_value(r[4]):<13}"
            f"{show_value(r[6])[:19]:<20}{format_date(r[8]):<12}{show_value(r[9]):<10}{show_value(r[10]):<7}"
            f"{show_value(r[11])[:24]:<25}{show_value(r[17]):<12}"
        )

    line(150)


def print_consultation_details(row, show_medical=True):
    print("\nCONSULTATION DETAILS")
    line()
    print(f"Consultation ID : {row[0]}")
    print(f"Appointment ID  : {row[1]}")
    print(f"Patient         : {row[3]} ({row[2]})")
    print(f"Mobile          : {row[4]}")
    print(f"Doctor          : {row[6]} ({row[5]})")
    print(f"Specialization  : {row[7]}")
    print(f"Date            : {format_date(row[8])}")
    print(f"Time            : {show_value(row[9])}")
    print(f"Token No        : {show_value(row[10])}")
    print(f"Reason For Visit: {show_value(row[11])}")
    print(f"Status          : {show_value(row[17])}")

    if show_medical:
        print(f"Symptoms        : {show_value(row[12])}")
        print(f"Diagnosis       : {show_value(row[13])}")
        print(f"Prescription    : {show_value(row[14])}")
        print(f"Doctor Notes    : {show_value(row[15])}")
        print(f"Follow Up Date  : {show_value(row[16])}")

    line()


def print_full_consultation_rows(rows):
    if not rows:
        print("\nNo consultation records found.")
        return

    line(180)
    print("CONSULTATION RECORDS")
    line(180)
    print(
        f"{'No':<5}{'CID':<8}{'APPT':<8}{'PATIENT':<20}{'DOCTOR':<20}{'DATE':<12}{'TIME':<10}"
        f"{'TOKEN':<7}{'SYMPTOMS':<20}{'DIAGNOSIS':<20}{'PRESCRIPTION':<22}{'FOLLOWUP':<12}{'STATUS':<12}"
    )
    small_line(180)

    for i, r in enumerate(rows, start=1):
        print(
            f"{i:<5}{r[0]:<8}{r[1]:<8}{show_value(r[3])[:19]:<20}{show_value(r[6])[:19]:<20}"
            f"{format_date(r[8]):<12}{show_value(r[9]):<10}{show_value(r[10]):<7}"
            f"{show_value(r[12])[:19]:<20}{show_value(r[13])[:19]:<20}{show_value(r[14])[:21]:<22}"
            f"{show_value(r[16]):<12}{show_value(r[17]):<12}"
        )

    line(180)


# =========================
# SELECTION
# =========================
def select_consultation(rows):
    print_patient_list(rows)

    if not rows:
        return None

    print("You can select by number or Consultation ID. Type back to return.")

    while True:
        value = ask("\nSelect patient/consultation: ")

        if value is None:
            return None

        if value.isdigit():
            selected = int(value)
            if 1 <= selected <= len(rows):
                return rows[selected - 1]
            print("Invalid number.")
            continue

        for row in rows:
            if value.upper() == row[0].upper():
                return row

        print("Invalid selection. Enter list number or Consultation ID.")


# =========================
# DOCTOR CONSULTATION ENTRY
# =========================
def fetch_today_doctor_patients(conn, doctor_id, only_pending=True):
    if only_pending:
        status_filter = "AND UPPER(c.CONSULTATION_STATUS) = 'PENDING' AND UPPER(a.STATUS) = 'BOOKED'"
    else:
        status_filter = ""

    return fetch_consultations(
        conn,
        f"""
        WHERE TRUNC(a.APPOINTMENT_DATE) = TRUNC(SYSDATE)
          AND UPPER(a.DOCTOR_ID) = UPPER(:did)
          {status_filter}
        """,
        {"did": doctor_id}
    )


def consultation_form(row):
    print_consultation_details(row, show_medical=False)

    print("\nDOCTOR ENTRY FORM")
    line()
    print("Enter consultation details. Type back/cancel anytime to stop.")

    symptoms = ask_required("Symptoms: ")
    if symptoms is None:
        return None

    diagnosis = ask_required("Diagnosis: ")
    if diagnosis is None:
        return None

    prescription = ask_required("Prescription: ")
    if prescription is None:
        return None

    doctor_notes = ask("Doctor Notes (optional): ", allow_empty=True)
    if doctor_notes is None:
        return None
    if doctor_notes == "":
        doctor_notes = None

    follow_up_date = input_follow_up_date("Follow Up Date (DD-MM-YYYY or press Enter for no follow-up): ")
    if follow_up_date is None and follow_up_date != "":
        # None means either back/cancel or no follow-up. Here input_follow_up_date returns None for both.
        # Ask confirmation to continue without follow-up.
        confirm_no_followup = ask_yes_no("No follow-up date. Continue? (yes/no): ")
        if not confirm_no_followup:
            return None

    print("\nCONFIRM CONSULTATION")
    line()
    print(f"Patient      : {row[3]} ({row[2]})")
    print(f"Doctor       : {row[6]} ({row[5]})")
    print(f"Symptoms     : {symptoms}")
    print(f"Diagnosis    : {diagnosis}")
    print(f"Prescription : {prescription}")
    print(f"Doctor Notes : {show_value(doctor_notes)}")
    print(f"Follow Up    : {show_value(follow_up_date)}")
    print("Status       : Completed")
    line()

    confirm = ask_yes_no("Save consultation? (yes/no): ")
    if not confirm:
        print("\nConsultation not saved.")
        return None

    return {
        "symptoms": symptoms,
        "diagnosis": diagnosis,
        "prescription": prescription,
        "doctor_notes": doctor_notes,
        "follow_up_date": follow_up_date
    }


def save_consultation(conn, row, data):
    cursor = conn.cursor()

    try:
        if data["follow_up_date"]:
            cursor.execute("""
                UPDATE CONSULTATION
                SET SYMPTOMS = :symptoms,
                    DIAGNOSIS = :diagnosis,
                    PRESCRIPTION = :prescription,
                    DOCTOR_NOTES = :notes,
                    FOLLOW_UP_DATE = TO_DATE(:followup, 'DD-MM-YYYY'),
                    CONSULTATION_STATUS = 'Completed'
                WHERE CONSULTATION_ID = :cid
            """, {
                "symptoms": data["symptoms"],
                "diagnosis": data["diagnosis"],
                "prescription": data["prescription"],
                "notes": data["doctor_notes"],
                "followup": data["follow_up_date"],
                "cid": row[0]
            })
        else:
            cursor.execute("""
                UPDATE CONSULTATION
                SET SYMPTOMS = :symptoms,
                    DIAGNOSIS = :diagnosis,
                    PRESCRIPTION = :prescription,
                    DOCTOR_NOTES = :notes,
                    FOLLOW_UP_DATE = NULL,
                    CONSULTATION_STATUS = 'Completed'
                WHERE CONSULTATION_ID = :cid
            """, {
                "symptoms": data["symptoms"],
                "diagnosis": data["diagnosis"],
                "prescription": data["prescription"],
                "notes": data["doctor_notes"],
                "cid": row[0]
            })

        cursor.execute("""
            UPDATE APPOINTMENT
            SET STATUS = 'Completed'
            WHERE APPOINTMENT_ID = :aid
        """, {"aid": row[1]})

        conn.commit()
        print("\nConsultation saved successfully.")
        print("Appointment status updated to Completed.")

    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nError while saving consultation:")
        print(e)


def doctor_consultation_entry(conn):
    auto_sync(conn)

    line()
    print("DOCTOR CONSULTATION ENTRY")
    line()

    while True:
        doctor_id = ask_required("Enter Doctor ID: ")
        if doctor_id is None:
            return

        doctor = get_doctor(conn, doctor_id)
        if doctor:
            break

        print("\nDoctor ID not found. Please check the ID and try again.")
        retry = ask_yes_no("Try again? (yes/no): ")
        if not retry:
            return

    print(f"\nDoctor: {doctor[1]} ({doctor[2]})")

    while True:
        print("""
1. Pending Patients Today
2. All Patients Today
3. Back
""")
        choice = ask("Enter choice: ")
        if choice is None or choice == "3":
            return

        if choice == "1":
            rows = fetch_today_doctor_patients(conn, doctor_id, only_pending=True)
        elif choice == "2":
            rows = fetch_today_doctor_patients(conn, doctor_id, only_pending=False)
        else:
            print("Invalid choice.")
            continue

        selected = select_consultation(rows)
        if not selected:
            continue

        if clean(selected[17]).upper() == "COMPLETED":
            print("\nThis consultation is already completed.")
            edit = ask_yes_no("Do you want to edit and save again? (yes/no): ")
            if not edit:
                continue

        data = consultation_form(selected)
        if not data:
            continue

        save_consultation(conn, selected, data)
        pause()
        return


# =========================
# TODAY CONSULTATIONS
# =========================
def today_consultations(conn):
    while True:
        auto_sync(conn)

        print("""
================ TODAY CONSULTATIONS ================
1. All Today Consultations
2. Doctor Consultation Entry
3. View by Doctor ID
4. Back
=====================================================
""")
        choice = ask("Enter choice: ")

        if choice is None or choice == "4":
            return

        if choice == "1":
            rows = fetch_consultations(conn, "WHERE TRUNC(a.APPOINTMENT_DATE) = TRUNC(SYSDATE)")
            print_full_consultation_rows(rows)
            pause()

        elif choice == "2":
            doctor_consultation_entry(conn)

        elif choice == "3":
            doctor_id = ask_required("Enter Doctor ID: ")
            if doctor_id is None:
                continue

            doctor = get_doctor(conn, doctor_id)
            if not doctor:
                print("\nDoctor ID not found.")
                continue

            rows = fetch_today_doctor_patients(conn, doctor_id, only_pending=False)
            print_full_consultation_rows(rows)
            pause()

        else:
            print("Invalid choice.")


# =========================
# UPDATE CONSULTATION
# =========================
def search_consultation(conn):
    while True:
        print("""
================ SEARCH CONSULTATION ================
1. Search by Consultation ID
2. Search by Appointment ID
3. Search by Patient ID
4. Search by Patient Mobile
5. Back
=====================================================
""")
        choice = ask("Enter choice: ")

        if choice is None or choice == "5":
            return None

        if choice == "1":
            value = ask_required("Enter Consultation ID: ")
            if value is None:
                return None
            rows = fetch_consultations(conn, "WHERE UPPER(c.CONSULTATION_ID) = UPPER(:v)", {"v": value})

        elif choice == "2":
            value = ask_required("Enter Appointment ID: ")
            if value is None:
                return None
            rows = fetch_consultations(conn, "WHERE UPPER(c.APPOINTMENT_ID) = UPPER(:v)", {"v": value})

        elif choice == "3":
            value = ask_required("Enter Patient ID: ")
            if value is None:
                return None
            rows = fetch_consultations(conn, "WHERE UPPER(a.PATIENT_ID) = UPPER(:v)", {"v": value})

        elif choice == "4":
            value = ask_required("Enter Patient Mobile: ")
            if value is None:
                return None
            rows = fetch_consultations(conn, "WHERE p.PHONE = :v", {"v": value})

        else:
            print("Invalid choice.")
            continue

        selected = select_consultation(rows)
        if selected:
            return selected


def update_consultation_record(conn):
    auto_sync(conn)

    row = search_consultation(conn)
    if not row:
        return

    while True:
        print_consultation_details(row, show_medical=True)

        print("""
Which field do you want to update?
1. Complete Full Doctor Form
2. Symptoms
3. Diagnosis
4. Prescription
5. Doctor Notes
6. Follow Up Date
7. Status
8. Back
""")
        choice = ask("Enter choice: ")

        if choice is None or choice == "8":
            return

        cursor = conn.cursor()

        try:
            if choice == "1":
                data = consultation_form(row)
                if data:
                    save_consultation(conn, row, data)
                return

            elif choice == "2":
                value = ask_required("Enter Symptoms: ")
                if value is None:
                    return
                cursor.execute("UPDATE CONSULTATION SET SYMPTOMS = :v WHERE CONSULTATION_ID = :cid", {"v": value, "cid": row[0]})

            elif choice == "3":
                value = ask_required("Enter Diagnosis: ")
                if value is None:
                    return
                cursor.execute("UPDATE CONSULTATION SET DIAGNOSIS = :v WHERE CONSULTATION_ID = :cid", {"v": value, "cid": row[0]})

            elif choice == "4":
                value = ask_required("Enter Prescription: ")
                if value is None:
                    return
                cursor.execute("UPDATE CONSULTATION SET PRESCRIPTION = :v WHERE CONSULTATION_ID = :cid", {"v": value, "cid": row[0]})

            elif choice == "5":
                value = ask("Enter Doctor Notes: ", allow_empty=True)
                if value is None:
                    return
                cursor.execute("UPDATE CONSULTATION SET DOCTOR_NOTES = :v WHERE CONSULTATION_ID = :cid", {"v": value or None, "cid": row[0]})

            elif choice == "6":
                value = input_follow_up_date("Enter Follow Up Date (DD-MM-YYYY or press Enter for no follow-up): ")
                if value:
                    cursor.execute("""
                        UPDATE CONSULTATION
                        SET FOLLOW_UP_DATE = TO_DATE(:v, 'DD-MM-YYYY')
                        WHERE CONSULTATION_ID = :cid
                    """, {"v": value, "cid": row[0]})
                else:
                    cursor.execute("UPDATE CONSULTATION SET FOLLOW_UP_DATE = NULL WHERE CONSULTATION_ID = :cid", {"cid": row[0]})

            elif choice == "7":
                print("""
1. Completed
2. Pending
3. Patient Unavailable
4. Back
""")
                status_choice = ask("Enter choice: ")
                if status_choice is None or status_choice == "4":
                    return

                status_map = {
                    "1": "Completed",
                    "2": "Pending",
                    "3": "Patient Unavailable"
                }

                if status_choice not in status_map:
                    print("Invalid status.")
                    continue

                new_status = status_map[status_choice]

                cursor.execute("""
                    UPDATE CONSULTATION
                    SET CONSULTATION_STATUS = :s
                    WHERE CONSULTATION_ID = :cid
                """, {"s": new_status, "cid": row[0]})

                if new_status == "Completed":
                    cursor.execute("UPDATE APPOINTMENT SET STATUS = 'Completed' WHERE APPOINTMENT_ID = :aid", {"aid": row[1]})
                else:
                    cursor.execute("UPDATE APPOINTMENT SET STATUS = 'Booked' WHERE APPOINTMENT_ID = :aid", {"aid": row[1]})

            else:
                print("Invalid choice.")
                continue

            conn.commit()
            print("\nConsultation record updated successfully.")
            return

        except oracledb.DatabaseError as e:
            conn.rollback()
            print("\nError while updating consultation:")
            print(e)
            return


# =========================
# VIEW MENUS
# =========================
def view_by_date(conn):
    auto_sync(conn)
    date_value = input_date("Enter Date (DD-MM-YYYY): ")
    if date_value is None:
        return

    rows = fetch_consultations(
        conn,
        "WHERE TRUNC(a.APPOINTMENT_DATE) = TO_DATE(:dt, 'DD-MM-YYYY')",
        {"dt": date_value}
    )
    print_full_consultation_rows(rows)


def view_completed(conn):
    auto_sync(conn)
    rows = fetch_consultations(conn, "WHERE UPPER(c.CONSULTATION_STATUS) = 'COMPLETED'")
    print_full_consultation_rows(rows)


def view_pending(conn):
    auto_sync(conn)
    rows = fetch_consultations(conn, "WHERE UPPER(c.CONSULTATION_STATUS) = 'PENDING'")
    print_full_consultation_rows(rows)


# =========================
# MAIN MENU
# =========================
def consultation_management_menu():
    conn = get_connection()
    if conn is None:
        return

    try:
        auto_sync(conn)

        while True:
            print("""
================ CONSULTATION MANAGEMENT ================
1. Today's Consultations
2. Doctor Consultation Entry
3. Update Consultation Record
4. View Consultations By Date
5. View Completed Consultations
6. View Pending Consultations
7. Back / Exit
=========================================================
""")
            choice = ask("Enter choice: ")
            auto_sync(conn)

            if choice is None or choice == "7":
                print("Back to Main Menu.")
                break

            elif choice == "1":
                today_consultations(conn)

            elif choice == "2":
                doctor_consultation_entry(conn)

            elif choice == "3":
                update_consultation_record(conn)
                pause()

            elif choice == "4":
                view_by_date(conn)
                pause()

            elif choice == "5":
                view_completed(conn)
                pause()

            elif choice == "6":
                view_pending(conn)
                pause()

            else:
                print("Invalid choice. Please try again.")

    finally:
        conn.close()


if __name__ == "__main__":
    consultation_management_menu()
