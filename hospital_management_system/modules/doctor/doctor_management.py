import oracledb
import re
from datetime import datetime


# Allow this module to run both from main.py and directly as a standalone file.
import os
import sys
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from config.db_connection import DB_USER, DB_PASSWORD, DB_DSN

SPECIALIZATIONS = {
    "1": "General Physician",
    "2": "ENT",
    "3": "Orthopedic",
    "4": "Cardiologist"
}

VALID_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def get_connection():
    return oracledb.connect(
        user=DB_USER,
        password=DB_PASSWORD,
        dsn=DB_DSN
    )


def read_input(message):
    value = input(message).strip()
    if value.lower() in ["back", "cancel", "0"]:
        return None
    return value


def generate_doctor_id():
    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            SELECT NVL(MAX(TO_NUMBER(SUBSTR(DOCTOR_ID, 2))), 0) + 1
            FROM DOCTOR_MASTER
            WHERE REGEXP_LIKE(DOCTOR_ID, '^D[0-9]+$')
        """)

        next_id = cur.fetchone()[0]
        return f"D{str(next_id).zfill(3)}"

    except Exception as e:
        print("Error generating Doctor ID:", e)
        return None

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def doctor_exists(doctor_id):
    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute(
            "SELECT COUNT(*) FROM DOCTOR_MASTER WHERE DOCTOR_ID = :1",
            [doctor_id]
        )

        count = cur.fetchone()[0]
        return count > 0

    except Exception as e:
        print("Error checking doctor ID:", e)
        return False

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def get_doctor_id(check_duplicate=True):
    while True:
        doctor_id = read_input("Enter Doctor ID like D001: ")
        if doctor_id is None:
            return None

        doctor_id = doctor_id.upper()

        if not re.fullmatch(r"D\d{3}", doctor_id):
            print("Invalid Doctor ID. Example: D001")
            continue

        exists = doctor_exists(doctor_id)

        if check_duplicate and exists:
            print("Doctor ID already exists.")
            continue

        if not check_duplicate and not exists:
            print("Doctor ID not found.")
            continue

        return doctor_id


def get_name():
    while True:
        name = read_input("Enter Doctor Name: ")
        if name is None:
            return None

        if re.fullmatch(r"[A-Za-z .]{3,50}", name):
            return name.title()

        print("Invalid name. Use only alphabets and spaces.")


def get_specialization():
    while True:
        print("\nSelect Specialization")
        print("1. General Physician")
        print("2. ENT")
        print("3. Orthopedic")
        print("4. Cardiologist")

        choice = read_input("Enter Choice: ")
        if choice is None:
            return None

        if choice in SPECIALIZATIONS:
            return SPECIALIZATIONS[choice]

        print("Invalid specialization choice.")


def get_phone():
    while True:
        phone = read_input("Enter Phone Number: ")
        if phone is None:
            return None

        if re.fullmatch(r"[6-9]\d{9}", phone):
            return phone

        print("Invalid phone number. Must be 10 digits and start with 6,7,8,9.")


def get_email():
    while True:
        email = read_input("Enter Email: ")
        if email is None:
            return None

        if re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email):
            return email.lower()

        print("Invalid email format.")


def get_experience():
    while True:
        exp = read_input("Enter Experience Years: ")
        if exp is None:
            return None

        if exp.isdigit() and 0 <= int(exp) <= 60:
            return int(exp)

        print("Experience must be between 0 and 60.")


def get_fee():
    while True:
        fee = read_input("Enter Consultation Fee: ")
        if fee is None:
            return None

        if fee.isdigit() and 1 <= int(fee) <= 10000:
            return int(fee)

        print("Fee must be between 1 and 10000.")


def get_available_days():
    while True:
        days = read_input("Enter Available Days like Mon,Tue,Wed: ")
        if days is None:
            return None

        day_list = [day.strip().title()[:3] for day in days.split(",") if day.strip()]

        if not day_list:
            print("Enter at least one day.")
            continue

        if len(day_list) != len(set(day_list)):
            print("Duplicate days are not allowed.")
            continue

        invalid_days = [day for day in day_list if day not in VALID_DAYS]

        if invalid_days:
            print("Invalid days:", ",".join(invalid_days))
            continue

        return ",".join(day_list)


def get_time(message):
    while True:
        time_text = read_input(message)
        if time_text is None:
            return None

        try:
            time_obj = datetime.strptime(time_text.upper(), "%I:%M %p")
            return time_obj.strftime("%I:%M %p")
        except ValueError:
            print("Invalid time format. Example: 09:00 AM")


def get_available_time():
    while True:
        from_time = get_time("Enter Available From like 09:00 AM: ")
        if from_time is None:
            return None, None

        to_time = get_time("Enter Available To like 11:00 AM: ")
        if to_time is None:
            return None, None

        from_obj = datetime.strptime(from_time, "%I:%M %p")
        to_obj = datetime.strptime(to_time, "%I:%M %p")

        if to_obj <= from_obj:
            print("To time must be greater than From time.")
            continue

        return from_time, to_time


def get_max_patients():
    while True:
        max_patients = read_input("Enter Max Patients Per Slot: ")
        if max_patients is None:
            return None

        if max_patients.isdigit() and 1 <= int(max_patients) <= 50:
            return int(max_patients)

        print("Max patients must be between 1 and 50.")


def get_status():
    while True:
        print("\nSelect Status")
        print("1. Active")
        print("2. Inactive")

        choice = read_input("Enter Choice: ")
        if choice is None:
            return None

        if choice == "1":
            return "Active"
        elif choice == "2":
            return "Inactive"

        print("Invalid status choice.")


def print_doctor(row):
    print(f"""
Doctor ID              : {row[0]}
Doctor Name            : {row[1]}
Specialization         : {row[2]}
Phone                  : {row[3]}
Email                  : {row[4]}
Experience Years       : {row[5]}
Consultation Fee       : {row[6]}
Available Days         : {row[7]}
Available From         : {row[8]}
Available To           : {row[9]}
Max Patients Per Slot  : {row[10]}
Status                 : {row[11]}
{"-" * 80}
""")


def show_doctor_ids_by_status():
    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        print("\n========== ACTIVE DOCTORS ==========")

        cur.execute("""
            SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION
            FROM DOCTOR_MASTER
            WHERE STATUS = 'Active'
            ORDER BY DOCTOR_ID
        """)

        active_rows = cur.fetchall()

        if active_rows:
            for row in active_rows:
                print(f"{row[0]} - {row[1]} ({row[2]})")
        else:
            print("No Active Doctors")

        print("\n========== INACTIVE DOCTORS ==========")

        cur.execute("""
            SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION
            FROM DOCTOR_MASTER
            WHERE STATUS = 'Inactive'
            ORDER BY DOCTOR_ID
        """)

        inactive_rows = cur.fetchall()

        if inactive_rows:
            for row in inactive_rows:
                print(f"{row[0]} - {row[1]} ({row[2]})")
        else:
            print("No Inactive Doctors")

        print("-" * 50)

    except Exception as e:
        print("Error loading doctor IDs:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def add_doctor():
    print("\n--- Add Doctor ---")
    print("Type 0, back, or cancel anytime to return.")

    doctor_id = generate_doctor_id()

    if doctor_id is None:
        print("Unable to generate Doctor ID.")
        return

    print("\nGenerated Doctor ID:", doctor_id)

    doctor_name = get_name()
    if doctor_name is None:
        return

    specialization = get_specialization()
    if specialization is None:
        return

    phone = get_phone()
    if phone is None:
        return

    email = get_email()
    if email is None:
        return

    experience = get_experience()
    if experience is None:
        return

    fee = get_fee()
    if fee is None:
        return

    available_days = get_available_days()
    if available_days is None:
        return

    available_from, available_to = get_available_time()
    if available_from is None:
        return

    max_patients = get_max_patients()
    if max_patients is None:
        return

    status = get_status()
    if status is None:
        return

    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            INSERT INTO DOCTOR_MASTER
            (
                DOCTOR_ID,
                DOCTOR_NAME,
                SPECIALIZATION,
                PHONE,
                EMAIL,
                EXPERIENCE_YEARS,
                CONSULTATION_FEE,
                AVAILABLE_DAYS,
                AVAILABLE_FROM,
                AVAILABLE_TO,
                MAX_PATIENTS_PER_SLOT,
                STATUS
            )
            VALUES (:1,:2,:3,:4,:5,:6,:7,:8,:9,:10,:11,:12)
        """, [
            doctor_id,
            doctor_name,
            specialization,
            phone,
            email,
            experience,
            fee,
            available_days,
            available_from,
            available_to,
            max_patients,
            status
        ])

        con.commit()
        print("Doctor added successfully.")

    except Exception as e:
        if con:
            con.rollback()
        print("Error while adding doctor:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def view_all_doctors():
    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            SELECT DOCTOR_ID,
                   DOCTOR_NAME,
                   SPECIALIZATION,
                   PHONE,
                   EMAIL,
                   EXPERIENCE_YEARS,
                   CONSULTATION_FEE,
                   AVAILABLE_DAYS,
                   AVAILABLE_FROM,
                   AVAILABLE_TO,
                   MAX_PATIENTS_PER_SLOT,
                   STATUS
            FROM DOCTOR_MASTER
            ORDER BY DOCTOR_ID
        """)

        rows = cur.fetchall()

        if not rows:
            print("No doctors found.")
            return

        print("\n========== ALL DOCTOR DETAILS ==========")
        print("Total Doctors:", len(rows))

        for row in rows:
            print_doctor(row)

    except Exception as e:
        print("Error while viewing doctors:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def search_by_doctor_id():
    doctor_id = input("Enter Doctor ID: ").strip().upper()

    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION, PHONE, EMAIL,
                   EXPERIENCE_YEARS, CONSULTATION_FEE, AVAILABLE_DAYS,
                   AVAILABLE_FROM, AVAILABLE_TO, MAX_PATIENTS_PER_SLOT, STATUS
            FROM DOCTOR_MASTER
            WHERE DOCTOR_ID = :1
        """, [doctor_id])

        rows = cur.fetchall()

        if not rows:
            print("No matching doctors found.")
        else:
            for row in rows:
                print_doctor(row)

    except Exception as e:
        print("Error while searching by doctor ID:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def search_by_doctor_name():
    doctor_name = input("Enter Doctor Name: ").strip()

    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION, PHONE, EMAIL,
                   EXPERIENCE_YEARS, CONSULTATION_FEE, AVAILABLE_DAYS,
                   AVAILABLE_FROM, AVAILABLE_TO, MAX_PATIENTS_PER_SLOT, STATUS
            FROM DOCTOR_MASTER
            WHERE LOWER(DOCTOR_NAME) LIKE LOWER(:1)
            ORDER BY DOCTOR_ID
        """, [f"%{doctor_name}%"])

        rows = cur.fetchall()

        if not rows:
            print("No matching doctors found.")
        else:
            for row in rows:
                print_doctor(row)

    except Exception as e:
        print("Error while searching by doctor name:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def search_by_specialization():
    specialization = get_specialization()
    if specialization is None:
        return

    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION, PHONE, EMAIL,
                   EXPERIENCE_YEARS, CONSULTATION_FEE, AVAILABLE_DAYS,
                   AVAILABLE_FROM, AVAILABLE_TO, MAX_PATIENTS_PER_SLOT, STATUS
            FROM DOCTOR_MASTER
            WHERE SPECIALIZATION = :1
            ORDER BY DOCTOR_ID
        """, [specialization])

        rows = cur.fetchall()

        if not rows:
            print("No matching doctors found.")
        else:
            for row in rows:
                print_doctor(row)

    except Exception as e:
        print("Error while searching by specialization:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def search_by_day():
    day = input("Enter Day like Mon: ").strip().title()[:3]

    if day not in VALID_DAYS:
        print("Invalid day.")
        return

    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION, PHONE, EMAIL,
                   EXPERIENCE_YEARS, CONSULTATION_FEE, AVAILABLE_DAYS,
                   AVAILABLE_FROM, AVAILABLE_TO, MAX_PATIENTS_PER_SLOT, STATUS
            FROM DOCTOR_MASTER
            WHERE ',' || AVAILABLE_DAYS || ',' LIKE :1
            ORDER BY DOCTOR_ID
        """, [f"%,{day},%"])

        rows = cur.fetchall()

        if not rows:
            print("No matching doctors found.")
        else:
            for row in rows:
                print_doctor(row)

    except Exception as e:
        print("Error while searching by available day:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def view_doctors():
    while True:
        print("\n===== VIEW DOCTORS =====")
        print("1. View All Doctors")
        print("2. Search By Doctor ID")
        print("3. Search By Doctor Name")
        print("4. Search By Specialization")
        print("5. Search By Available Day")
        print("6. Back")

        choice = input("Enter Choice: ").strip()

        if choice == "1":
            view_all_doctors()

        elif choice == "2":
            search_by_doctor_id()

        elif choice == "3":
            search_by_doctor_name()

        elif choice == "4":
            search_by_specialization()

        elif choice == "5":
            search_by_day()

        elif choice == "6":
            break

        else:
            print("Invalid Choice")


def update_doctor():
    print("\n--- Update Doctor ---")
    print("Type 0, back, or cancel anytime to return.")

    show_doctor_ids_by_status()

    doctor_id = get_doctor_id(False)
    if doctor_id is None:
        return

    while True:
        print("\nWhich field do you want to update?")
        print("1. Doctor Name")
        print("2. Specialization")
        print("3. Phone")
        print("4. Email")
        print("5. Experience Years")
        print("6. Consultation Fee")
        print("7. Available Days")
        print("8. Available Time")
        print("9. Max Patients Per Slot")
        print("10. Status")
        print("11. Back")

        choice = input("Enter Choice: ").strip()

        column = None
        value = None

        if choice == "1":
            column = "DOCTOR_NAME"
            value = get_name()

        elif choice == "2":
            column = "SPECIALIZATION"
            value = get_specialization()

        elif choice == "3":
            column = "PHONE"
            value = get_phone()

        elif choice == "4":
            column = "EMAIL"
            value = get_email()

        elif choice == "5":
            column = "EXPERIENCE_YEARS"
            value = get_experience()

        elif choice == "6":
            column = "CONSULTATION_FEE"
            value = get_fee()

        elif choice == "7":
            column = "AVAILABLE_DAYS"
            value = get_available_days()

        elif choice == "8":
            available_from, available_to = get_available_time()
            if available_from is None:
                return

            con = None
            cur = None

            try:
                con = get_connection()
                cur = con.cursor()

                cur.execute("""
                    UPDATE DOCTOR_MASTER
                    SET AVAILABLE_FROM = :1,
                        AVAILABLE_TO = :2
                    WHERE DOCTOR_ID = :3
                """, [available_from, available_to, doctor_id])

                con.commit()
                print("Available time updated successfully.")

            except Exception as e:
                if con:
                    con.rollback()
                print("Error while updating time:", e)

            finally:
                if cur:
                    cur.close()
                if con:
                    con.close()

            continue

        elif choice == "9":
            column = "MAX_PATIENTS_PER_SLOT"
            value = get_max_patients()

        elif choice == "10":
            column = "STATUS"
            value = get_status()

        elif choice == "11":
            print("Back to Doctor Menu.")
            break

        else:
            print("Invalid choice.")
            continue

        if value is None:
            return

        con = None
        cur = None

        try:
            con = get_connection()
            cur = con.cursor()

            query = f"""
                UPDATE DOCTOR_MASTER
                SET {column} = :1
                WHERE DOCTOR_ID = :2
            """

            cur.execute(query, [value, doctor_id])
            con.commit()

            if cur.rowcount > 0:
                print("Doctor updated successfully.")
            else:
                print("Doctor ID not found.")

        except Exception as e:
            if con:
                con.rollback()
            print("Error while updating doctor:", e)

        finally:
            if cur:
                cur.close()
            if con:
                con.close()


def delete_doctor():
    print("\n--- Delete Doctor ---")
    print("Type 0, back, or cancel anytime to return.")

    show_doctor_ids_by_status()

    doctor_id = get_doctor_id(False)
    if doctor_id is None:
        return

    confirm = input("Are you sure you want to delete this doctor? Yes/No: ").strip().lower()

    if confirm not in ["yes", "y"]:
        print("Delete cancelled.")
        return

    con = None
    cur = None

    try:
        con = get_connection()
        cur = con.cursor()

        cur.execute(
            "DELETE FROM DOCTOR_MASTER WHERE DOCTOR_ID = :1",
            [doctor_id]
        )

        con.commit()

        if cur.rowcount > 0:
            print("Doctor deleted successfully.")
        else:
            print("Doctor ID not found.")

    except Exception as e:
        if con:
            con.rollback()
        print("Error while deleting doctor:", e)

    finally:
        if cur:
            cur.close()
        if con:
            con.close()


def doctor_menu():
    while True:
        print("\n==================================")
        print("       DOCTOR MANAGEMENT")
        print("==================================")
        print("1. Add Doctor")
        print("2. View Doctors")
        print("3. Update Doctor")
        print("4. Delete Doctor")
        print("5. Back to Main Menu")

        choice = input("Enter Your Choice: ").strip()

        if choice == "1":
            add_doctor()

        elif choice == "2":
            view_doctors()

        elif choice == "3":
            update_doctor()

        elif choice == "4":
            delete_doctor()

        elif choice == "5":
            print("Returning to Main Menu...")
            break

        else:
            print("Invalid choice. Please enter 1 to 5.")


if __name__ == "__main__":
    doctor_menu()
