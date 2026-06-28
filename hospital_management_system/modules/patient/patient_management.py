import oracledb
import re

# =====================================================
# PATIENT MANAGEMENT MODULE - ORACLE PATIENT_MASTER
# Complete updated file
#
# Features:
# 1. Auto Patient ID generation
# 2. No DATE_OF_BIRTH column used
# 3. View/Search patients menu
# 4. Update/Delete shows Patient ID range only, like P001 to P010
# 5. Email and Blood Group are optional
# 6. Optional fields accept blank, none, no, nil, na, unknown
#
# Table Columns:
# PATIENT_ID, PATIENT_NAME, AGE, GENDER, PHONE, EMAIL,
# ADDRESS, CITY, BLOOD_GROUP, EMERGENCY_CONTACT, REGISTRATION_DATE
# =====================================================


# Allow this module to run both from main.py and directly as a standalone file.
import os
import sys
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from config.db_connection import DB_USER, DB_PASSWORD, DB_DSN

CANCEL_WORDS = {"0", "b", "back", "cancel"}
EMPTY_WORDS = {"", "none", "no", "nil", "na", "n/a", "unknown", "-"}


class CancelInput(Exception):
    pass


def get_connection():
    try:
        return oracledb.connect(
            user=DB_USER,
            password=DB_PASSWORD,
            dsn=DB_DSN
        )
    except Exception as e:
        print("\nDatabase connection failed.")
        print("Please check username, password, DSN, and internet connection.")
        print("Error:", e)
        return None


def pause():
    input("\nPress Enter to continue...")


def show_cancel_help():
    print("\nTip: Enter 0 or B anytime to cancel and go back.")


def read_input(message):
    value = input(message).strip()
    if value.lower() in CANCEL_WORDS:
        raise CancelInput()
    return value


def is_empty_value(value):
    return value.strip().lower() in EMPTY_WORDS


def get_required_text(message):
    while True:
        value = read_input(message)
        if value:
            return value
        print("This field is required. Please enter a value.")


def get_optional_text(message):
    value = read_input(message)
    if is_empty_value(value):
        return None
    return value


def get_valid_id(message, prefix):
    pattern = "^" + prefix + r"[0-9]+$"

    while True:
        value = read_input(message).upper()

        if re.match(pattern, value):
            return value

        print(f"Invalid ID format. Example: {prefix}001")


def generate_patient_id(cursor):
    cursor.execute("""
        SELECT NVL(MAX(TO_NUMBER(SUBSTR(PATIENT_ID, 2))), 0) + 1
        FROM PATIENT_MASTER
        WHERE REGEXP_LIKE(PATIENT_ID, '^P[0-9]+$')
    """)

    next_id = cursor.fetchone()[0]
    return f"P{str(next_id).zfill(3)}"


def get_valid_choice(message, allowed_values):
    while True:
        value = read_input(message).strip()

        for item in allowed_values:
            if value.lower() == item.lower():
                return item

        print("Invalid choice. Please enter:", ", ".join(allowed_values))


def get_valid_age(message):
    while True:
        value = read_input(message)

        if value.isdigit() and 1 <= int(value) <= 120:
            return int(value)

        print("Invalid age. Please enter age between 1 and 120.")


def get_valid_phone(message, allow_blank=False):
    while True:
        value = read_input(message)

        if allow_blank and is_empty_value(value):
            return None

        if re.match(r"^[0-9]{10}$", value):
            return value

        print("Invalid phone number. Please enter exactly 10 digits.")
        if allow_blank:
            print("If not available, press Enter or type none.")


def get_valid_email(message, allow_blank=False):
    while True:
        value = read_input(message)

        if allow_blank and is_empty_value(value):
            return None

        if re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", value):
            return value.lower()

        print("Invalid email. Example: name@gmail.com")
        if allow_blank:
            print("If patient has no email, press Enter or type none.")


def get_blood_group(message):
    valid_groups = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]

    while True:
        value = read_input(message).upper()

        if is_empty_value(value):
            return None

        if value in valid_groups:
            return value

        print("Invalid blood group. Example: A+, B+, O-, AB+")
        print("If patient does not know blood group, press Enter or type none.")


def value_exists_for_other_patient(cursor, column_name, value, patient_id):
    if value is None or value == "":
        return False

    cursor.execute(
        f"""
        SELECT COUNT(*)
        FROM PATIENT_MASTER
        WHERE {column_name} = :1
        AND patient_id <> :2
        """,
        (value, patient_id)
    )

    return cursor.fetchone()[0] > 0


def get_patient_full_details(cursor, patient_id):
    cursor.execute("""
        SELECT patient_id,
               patient_name,
               age,
               gender,
               phone,
               email,
               address,
               city,
               blood_group,
               emergency_contact,
               registration_date
        FROM PATIENT_MASTER
        WHERE patient_id = :1
    """, (patient_id,))

    return cursor.fetchone()


def print_patient(row, serial_no=None):
    if row is None:
        print("No patient details found.")
        return

    print("\n" + "-" * 65)

    if serial_no is not None:
        print("S.No               :", serial_no)

    print("Patient ID         :", row[0])
    print("Patient Name       :", row[1])
    print("Age                :", row[2])
    print("Gender             :", row[3])
    print("Phone              :", row[4])
    print("Email              :", row[5] if row[5] else "Not Provided")
    print("Address            :", row[6] if row[6] else "Not Provided")
    print("City               :", row[7] if row[7] else "Not Provided")
    print("Blood Group        :", row[8] if row[8] else "Not Known")
    print("Emergency Contact  :", row[9] if row[9] else "Not Provided")
    print("Registration Date  :", row[10])
    print("-" * 65)


def print_patient_list(records):
    if not records:
        print("\nNo patient records found.")
        return

    print("\nTotal Patients:", len(records))

    for serial_no, row in enumerate(records, start=1):
        print_patient(row, serial_no)


def show_patient_ids(cursor):
    cursor.execute("""
        SELECT patient_id
        FROM PATIENT_MASTER
        WHERE REGEXP_LIKE(patient_id, '^P[0-9]+$')
        ORDER BY TO_NUMBER(SUBSTR(patient_id, 2))
    """)

    rows = cursor.fetchall()

    if not rows:
        print("\nNo patients found.")
        return

    first_id = rows[0][0]
    last_id = rows[-1][0]

    print("\n========== PATIENT ID RANGE ==========")
    print(f"Available Patient IDs : {first_id} to {last_id}")
    print("=" * 40)


def add_patient(cursor, conn):
    show_cancel_help()

    patient_id = generate_patient_id(cursor)
    print("\nGenerated Patient ID:", patient_id)

    patient_name = get_required_text("Enter Patient Name: ")
    age = get_valid_age("Enter Age: ")
    gender = get_valid_choice(
        "Enter Gender Male/Female/Other: ",
        ["Male", "Female", "Other"]
    )

    phone = get_valid_phone("Enter Phone Number: ")

    if value_exists_for_other_patient(cursor, "phone", phone, patient_id):
        print("\nThis phone number is already used by another patient.")
        return

    email = get_valid_email("Enter Email (optional): ", allow_blank=True)

    if value_exists_for_other_patient(cursor, "email", email, patient_id):
        print("\nThis email is already used by another patient.")
        return

    address = get_optional_text("Enter Address (optional): ")
    city = get_optional_text("Enter City (optional): ")
    blood_group = get_blood_group("Enter Blood Group (optional): ")
    emergency_contact = get_valid_phone("Enter Emergency Contact (optional): ", allow_blank=True)

    cursor.execute("""
        INSERT INTO PATIENT_MASTER
        (
            patient_id,
            patient_name,
            age,
            gender,
            phone,
            email,
            address,
            city,
            blood_group,
            emergency_contact,
            registration_date
        )
        VALUES
        (
            :1, :2, :3, :4, :5,
            :6, :7, :8, :9, :10,
            SYSDATE
        )
    """, (
        patient_id,
        patient_name,
        age,
        gender,
        phone,
        email,
        address,
        city,
        blood_group,
        emergency_contact
    ))

    conn.commit()
    print("\nPatient added successfully.")
    print("Patient ID:", patient_id)


def view_all_patients(cursor):
    cursor.execute("""
        SELECT patient_id,
               patient_name,
               age,
               gender,
               phone,
               email,
               address,
               city,
               blood_group,
               emergency_contact,
               registration_date
        FROM PATIENT_MASTER
        ORDER BY patient_id
    """)

    print("\n========== ALL PATIENTS ==========")
    print_patient_list(cursor.fetchall())


def search_by_patient_id(cursor):
    show_cancel_help()

    patient_id = get_valid_id("Enter Patient ID to Search: ", "P")
    row = get_patient_full_details(cursor, patient_id)

    if row:
        print("\nPatient found.")
        print_patient(row)
    else:
        print("\nPatient not found. Please check Patient ID.")


def search_by_patient_name(cursor):
    show_cancel_help()

    name = get_required_text("Enter Patient Name to Search: ")

    cursor.execute("""
        SELECT patient_id,
               patient_name,
               age,
               gender,
               phone,
               email,
               address,
               city,
               blood_group,
               emergency_contact,
               registration_date
        FROM PATIENT_MASTER
        WHERE LOWER(patient_name) LIKE LOWER(:1)
        ORDER BY patient_id
    """, ("%" + name + "%",))

    print("\n========== SEARCH BY PATIENT NAME ==========")
    print_patient_list(cursor.fetchall())


def search_by_city(cursor):
    show_cancel_help()

    city = get_required_text("Enter City to Search: ")

    cursor.execute("""
        SELECT patient_id,
               patient_name,
               age,
               gender,
               phone,
               email,
               address,
               city,
               blood_group,
               emergency_contact,
               registration_date
        FROM PATIENT_MASTER
        WHERE LOWER(city) LIKE LOWER(:1)
        ORDER BY patient_id
    """, ("%" + city + "%",))

    print("\n========== SEARCH BY CITY ==========")
    print_patient_list(cursor.fetchall())


def search_by_phone(cursor):
    show_cancel_help()

    phone = get_valid_phone("Enter Phone Number to Search: ")

    cursor.execute("""
        SELECT patient_id,
               patient_name,
               age,
               gender,
               phone,
               email,
               address,
               city,
               blood_group,
               emergency_contact,
               registration_date
        FROM PATIENT_MASTER
        WHERE phone = :1
        ORDER BY patient_id
    """, (phone,))

    print("\n========== SEARCH BY PHONE ==========")
    print_patient_list(cursor.fetchall())


def search_by_blood_group(cursor):
    show_cancel_help()

    blood_group = get_blood_group("Enter Blood Group to Search: ")

    if blood_group is None:
        print("\nBlood group not entered.")
        return

    cursor.execute("""
        SELECT patient_id,
               patient_name,
               age,
               gender,
               phone,
               email,
               address,
               city,
               blood_group,
               emergency_contact,
               registration_date
        FROM PATIENT_MASTER
        WHERE UPPER(blood_group) = UPPER(:1)
        ORDER BY patient_id
    """, (blood_group,))

    print("\n========== SEARCH BY BLOOD GROUP ==========")
    print_patient_list(cursor.fetchall())


def view_patients_menu(cursor):
    while True:
        print("\n===== VIEW PATIENTS =====")
        print("1. View All Patients")
        print("2. Search By Patient ID")
        print("3. Search By Patient Name")
        print("4. Search By City")
        print("5. Search By Phone")
        print("6. Search By Blood Group")
        print("7. Back")

        choice = input("Enter Choice: ").strip()

        try:
            if choice == "1":
                view_all_patients(cursor)
                pause()

            elif choice == "2":
                search_by_patient_id(cursor)
                pause()

            elif choice == "3":
                search_by_patient_name(cursor)
                pause()

            elif choice == "4":
                search_by_city(cursor)
                pause()

            elif choice == "5":
                search_by_phone(cursor)
                pause()

            elif choice == "6":
                search_by_blood_group(cursor)
                pause()

            elif choice == "7":
                break

            else:
                print("Invalid choice. Please enter 1 to 7.")

        except CancelInput:
            print("\nOperation cancelled. Back to View Patients Menu.")
            pause()


def update_patient(cursor, conn):
    show_cancel_help()
    show_patient_ids(cursor)

    patient_id = get_valid_id("Enter Patient ID to Update: ", "P")
    row = get_patient_full_details(cursor, patient_id)

    if row is None:
        print("\nPatient ID not found. Please check the ID and try again.")
        return

    print("\nCurrent Patient Details")
    print_patient(row)

    while True:
        print("\nWhich patient detail do you want to update?")
        print("1. Patient Name")
        print("2. Age")
        print("3. Gender")
        print("4. Phone")
        print("5. Email")
        print("6. Address")
        print("7. City")
        print("8. Blood Group")
        print("9. Emergency Contact")
        print("10. Back to Patient Menu")

        update_choice = read_input("Enter Your Choice: ")

        if update_choice == "1":
            new_value = get_required_text("Enter New Patient Name: ")
            cursor.execute(
                "UPDATE PATIENT_MASTER SET patient_name = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "2":
            new_value = get_valid_age("Enter New Age: ")
            cursor.execute(
                "UPDATE PATIENT_MASTER SET age = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "3":
            new_value = get_valid_choice(
                "Enter New Gender Male/Female/Other: ",
                ["Male", "Female", "Other"]
            )
            cursor.execute(
                "UPDATE PATIENT_MASTER SET gender = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "4":
            new_value = get_valid_phone("Enter New Phone Number: ")

            if value_exists_for_other_patient(cursor, "phone", new_value, patient_id):
                print("\nThis phone number is already used by another patient.")
                continue

            cursor.execute(
                "UPDATE PATIENT_MASTER SET phone = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "5":
            new_value = get_valid_email("Enter New Email (optional): ", allow_blank=True)

            if value_exists_for_other_patient(cursor, "email", new_value, patient_id):
                print("\nThis email is already used by another patient.")
                continue

            cursor.execute(
                "UPDATE PATIENT_MASTER SET email = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "6":
            new_value = get_optional_text("Enter New Address (optional): ")
            cursor.execute(
                "UPDATE PATIENT_MASTER SET address = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "7":
            new_value = get_optional_text("Enter New City (optional): ")
            cursor.execute(
                "UPDATE PATIENT_MASTER SET city = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "8":
            new_value = get_blood_group("Enter New Blood Group (optional): ")
            cursor.execute(
                "UPDATE PATIENT_MASTER SET blood_group = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "9":
            new_value = get_valid_phone(
                "Enter New Emergency Contact (optional): ",
                allow_blank=True
            )
            cursor.execute(
                "UPDATE PATIENT_MASTER SET emergency_contact = :1 WHERE patient_id = :2",
                (new_value, patient_id)
            )

        elif update_choice == "10":
            print("\nBack to Patient Menu.")
            break

        else:
            print("Invalid choice. Please choose a valid option.")
            continue

        conn.commit()
        print("\nPatient detail updated successfully.")
        print_patient(get_patient_full_details(cursor, patient_id))


def delete_patient(cursor, conn):
    show_cancel_help()
    show_patient_ids(cursor)

    patient_id = get_valid_id("Enter Patient ID to Delete: ", "P")
    row = get_patient_full_details(cursor, patient_id)

    if row is None:
        print("\nPatient ID not found. No record deleted.")
        return

    print("\nPatient details to delete:")
    print_patient(row)

    confirm = input("Are you sure you want to delete this patient? (yes/no): ").strip().lower()

    if confirm != "yes":
        print("Delete cancelled.")
        return

    try:
        cursor.execute(
            "DELETE FROM PATIENT_MASTER WHERE patient_id = :1",
            (patient_id,)
        )
        conn.commit()
        print("\nPatient deleted successfully.")

    except Exception as e:
        conn.rollback()
        print("\nCannot delete this patient because this patient may have appointments/consultations/bills.")
        print("First delete related records, then try again.")
        print("Error:", e)


def patient_management():
    conn = get_connection()

    if conn is None:
        return

    cursor = conn.cursor()

    while True:
        print("\n===== PATIENT MANAGEMENT =====")
        print("1. Add Patient")
        print("2. View Patients")
        print("3. Update Patient")
        print("4. Delete Patient")
        print("5. Back")

        choice = input("Enter Your Choice: ").strip()

        try:
            if choice == "1":
                add_patient(cursor, conn)
                pause()

            elif choice == "2":
                view_patients_menu(cursor)

            elif choice == "3":
                update_patient(cursor, conn)
                pause()

            elif choice == "4":
                delete_patient(cursor, conn)
                pause()

            elif choice == "5":
                print("Back to Main Menu.")
                break

            else:
                print("Invalid choice. Please enter 1 to 5.")

        except CancelInput:
            print("\nOperation cancelled. Back to Patient Menu.")
            pause()

        except oracledb.IntegrityError as e:
            conn.rollback()
            print("\nThis data already exists or violates a database rule.")
            print("Please check Patient ID, Phone, Email, or related records.")
            print("Error:", e)
            pause()

        except Exception as e:
            conn.rollback()
            print("\nSomething went wrong in Patient Module.")
            print("Error:", e)
            pause()

    cursor.close()
    conn.close()


if __name__ == "__main__":
    patient_management()
