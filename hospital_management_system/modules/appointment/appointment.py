"""
APPOINTMENT MANAGEMENT MODULE - USER FRIENDLY VERSION
====================================================

Tables used:
1. PATIENT_MASTER
2. DOCTOR_MASTER
3. APPOINTMENT

Main booking flow:
Old/New Patient -> Reason -> Appointment Type -> Show Slots -> Select Token -> Confirm -> Book

Important:
- Age, Gender, City are mandatory for new patient.
- Email, Address, Blood Group, Emergency Contact are optional.
- Past dates are not allowed.
- For today's date, already passed time slots are not shown as available.
- Every major input supports back/cancel/exit.
"""

import oracledb
from datetime import datetime, timedelta


# Allow this module to run both from main.py and directly as a standalone file.
import os
import sys
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from config.db_connection import DB_USER, DB_PASSWORD, DB_DSN

def get_connection():
    try:
        return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    except oracledb.DatabaseError as e:
        print("\nDatabase connection failed.")
        print(e)
        return None


def line(size=120):
    print("=" * size)


def small_line(size=120):
    print("-" * size)


def pause():
    input("\nPress Enter to continue...")


def clean(value):
    return "" if value is None else str(value).strip()


def ask(message, allow_empty=False):
    value = input(message).strip()
    if value.lower() in ["back", "cancel", "exit"]:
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
        if value in ["y", "yes"]:
            return True
        if value in ["n", "no"]:
            return False
        print("Please enter yes/no or y/n.")


def safe_int(value, default=0):
    try:
        return int(value)
    except Exception:
        return default


def parse_date(date_text):
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(clean(date_text), fmt).date()
        except ValueError:
            pass
    return None


def date_to_str(date_obj):
    return date_obj.strftime("%Y-%m-%d")


def date_to_display(date_obj):
    return date_obj.strftime("%d-%m-%Y")


def today_date():
    return datetime.now().date()


def now_datetime():
    return datetime.now()


def get_day_name(date_obj):
    return date_obj.strftime("%a")


def parse_time_to_datetime(time_value, base_date=None):
    if base_date is None:
        base_date = today_date()
    if isinstance(time_value, datetime):
        return datetime.combine(base_date, time_value.time())
    text = clean(time_value)
    for fmt in ("%I:%M %p", "%H:%M", "%H:%M:%S"):
        try:
            t = datetime.strptime(text, fmt).time()
            return datetime.combine(base_date, t)
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %I:%M:%S %p"):
        try:
            dt = datetime.strptime(text, fmt)
            return datetime.combine(base_date, dt.time())
        except ValueError:
            pass
    return None


def format_time(time_value):
    dt = parse_time_to_datetime(time_value)
    return dt.strftime("%I:%M %p") if dt else clean(time_value)


def ask_future_date(message):
    while True:
        value = ask(message)
        if value is None:
            return None
        date_obj = parse_date(value)
        if not date_obj:
            print("\nInvalid date format. Use DD-MM-YYYY or YYYY-MM-DD.")
            continue
        if date_obj < today_date():
            print("\nPast date is not allowed. Please enter today or future date.")
            continue
        return date_obj


# ========================= PATIENT FUNCTIONS =========================
def get_next_patient_id(cursor):
    cursor.execute("""
        SELECT NVL(MAX(TO_NUMBER(SUBSTR(PATIENT_ID, 2))), 0) + 1
        FROM PATIENT_MASTER
        WHERE REGEXP_LIKE(PATIENT_ID, '^P[0-9]+$')
    """)
    return f"P{int(cursor.fetchone()[0]):03d}"


def show_patient_id_range(cursor):
    cursor.execute("SELECT MIN(PATIENT_ID), MAX(PATIENT_ID), COUNT(*) FROM PATIENT_MASTER")
    min_id, max_id, total = cursor.fetchone()
    if total:
        print(f"\nAvailable Patient IDs: {min_id} to {max_id} | Total Patients: {total}")
    else:
        print("\nNo patients available.")


def get_patient_by_id(cursor, patient_id):
    cursor.execute("""
        SELECT PATIENT_ID, PATIENT_NAME, AGE, GENDER, PHONE, EMAIL,
               ADDRESS, CITY, BLOOD_GROUP, EMERGENCY_CONTACT,
               TO_CHAR(REGISTRATION_DATE, 'DD-MM-YYYY')
        FROM PATIENT_MASTER
        WHERE UPPER(PATIENT_ID) = UPPER(:pid)
    """, {"pid": patient_id})
    return cursor.fetchone()


def get_patients_by_mobile(cursor, mobile):
    cursor.execute("""
        SELECT PATIENT_ID, PATIENT_NAME, AGE, GENDER, PHONE, EMAIL,
               ADDRESS, CITY, BLOOD_GROUP, EMERGENCY_CONTACT,
               TO_CHAR(REGISTRATION_DATE, 'DD-MM-YYYY')
        FROM PATIENT_MASTER
        WHERE PHONE = :mobile
        ORDER BY PATIENT_ID
    """, {"mobile": mobile})
    return cursor.fetchall()


def print_patient_details(patient):
    print("\nPATIENT DETAILS")
    line()
    print(f"Patient ID        : {patient[0]}")
    print(f"Patient Name      : {patient[1]}")
    print(f"Age               : {clean(patient[2])}")
    print(f"Gender            : {clean(patient[3])}")
    print(f"Phone             : {clean(patient[4])}")
    print(f"Email             : {clean(patient[5])}")
    print(f"Address           : {clean(patient[6])}")
    print(f"City              : {clean(patient[7])}")
    print(f"Blood Group       : {clean(patient[8])}")
    print(f"Emergency Contact : {clean(patient[9])}")
    print(f"Registration Date : {clean(patient[10])}")
    line()


def select_patient_from_list(patients):
    print("\nMultiple patients found with this mobile number")
    small_line(90)
    print(f"{'No':<5}{'Patient ID':<12}{'Patient Name':<25}{'Age':<8}{'Gender':<12}{'City':<15}")
    small_line(90)
    for i, p in enumerate(patients, start=1):
        print(f"{i:<5}{p[0]:<12}{p[1]:<25}{clean(p[2]):<8}{clean(p[3]):<12}{clean(p[7]):<15}")
    print("0. Back")
    while True:
        choice = ask("\nSelect patient number: ")
        if choice is None or choice == "0":
            return None
        selected = safe_int(choice, 0)
        if 1 <= selected <= len(patients):
            return patients[selected - 1]
        print("Invalid selection.")


def select_old_patient(cursor):
    while True:
        line()
        print("OLD PATIENT SEARCH")
        line()
        print("1. Search by Patient ID")
        print("2. Search by Mobile Number")
        print("3. Back")
        choice = ask("Enter choice: ")
        if choice is None or choice == "3":
            return None
        if choice == "1":
            show_patient_id_range(cursor)
            patient_id = ask_required("\nEnter Patient ID: ")
            if patient_id is None:
                return None
            patient = get_patient_by_id(cursor, patient_id)
            if patient:
                print_patient_details(patient)
                confirm = ask_yes_no("Continue with this patient? (yes/no): ")
                if confirm:
                    return patient
                continue
            print("\nPatient ID not found.")
        elif choice == "2":
            mobile = ask_required("\nEnter Mobile Number: ")
            if mobile is None:
                return None
            patients = get_patients_by_mobile(cursor, mobile)
            if not patients:
                print("\nNo patient found with this mobile number.")
                continue
            patient = patients[0] if len(patients) == 1 else select_patient_from_list(patients)
            if not patient:
                continue
            print_patient_details(patient)
            confirm = ask_yes_no("Continue with this patient? (yes/no): ")
            if confirm:
                return patient
        else:
            print("\nInvalid choice.")


def ask_gender():
    while True:
        print("\nSelect Gender")
        print("1. Male")
        print("2. Female")
        print("3. Other")
        print("4. Back")
        choice = ask("Enter choice: ")
        if choice is None or choice == "4":
            return None
        gender_map = {"1": "Male", "2": "Female", "3": "Other"}
        if choice in gender_map:
            return gender_map[choice]
        print("Invalid choice.")


def add_new_patient(conn):
    cursor = conn.cursor()
    line()
    print("ADD NEW PATIENT")
    line()
    print("Type back/cancel/exit anytime to return.")
    patient_id = get_next_patient_id(cursor)
    print(f"\nGenerated Patient ID: {patient_id}")
    patient_name = ask_required("Enter Patient Name: ")
    if patient_name is None:
        return None
    while True:
        age_text = ask_required("Enter Age: ")
        if age_text is None:
            return None
        age = safe_int(age_text, -1)
        if 1 <= age <= 120:
            break
        print("Invalid age. Age must be between 1 and 120.")
    gender = ask_gender()
    if gender is None:
        return None
    phone = ask_required("Enter Phone Number: ")
    if phone is None:
        return None
    email = ask("Enter Email (optional): ", allow_empty=True)
    if email is None:
        return None
    email = email or None
    address = ask("Enter Address (optional): ", allow_empty=True)
    if address is None:
        return None
    address = address or None
    city = ask_required("Enter City: ")
    if city is None:
        return None
    blood_group = ask("Enter Blood Group (optional / unknown allowed): ", allow_empty=True)
    if blood_group is None:
        return None
    blood_group = blood_group or None
    emergency_contact = ask("Enter Emergency Contact (optional): ", allow_empty=True)
    if emergency_contact is None:
        return None
    emergency_contact = emergency_contact or None

    print("\nCONFIRM NEW PATIENT DETAILS")
    line()
    print(f"Patient ID        : {patient_id}")
    print(f"Patient Name      : {patient_name}")
    print(f"Age               : {age}")
    print(f"Gender            : {gender}")
    print(f"Phone             : {phone}")
    print(f"Email             : {clean(email)}")
    print(f"Address           : {clean(address)}")
    print(f"City              : {city}")
    print(f"Blood Group       : {clean(blood_group)}")
    print(f"Emergency Contact : {clean(emergency_contact)}")
    line()
    confirm = ask_yes_no("Save this patient? (yes/no): ")
    if not confirm:
        print("\nPatient registration cancelled.")
        return None
    try:
        cursor.execute("""
            INSERT INTO PATIENT_MASTER
            (PATIENT_ID, PATIENT_NAME, AGE, GENDER, PHONE, EMAIL, ADDRESS, CITY,
             BLOOD_GROUP, EMERGENCY_CONTACT, REGISTRATION_DATE)
            VALUES
            (:pid, :pname, :age, :gender, :phone, :email, :address, :city,
             :blood_group, :emergency_contact, SYSDATE)
        """, {
            "pid": patient_id, "pname": patient_name, "age": age, "gender": gender,
            "phone": phone, "email": email, "address": address, "city": city,
            "blood_group": blood_group, "emergency_contact": emergency_contact
        })
        conn.commit()
        print("\nNew patient added successfully.")
        patient = get_patient_by_id(cursor, patient_id)
        print_patient_details(patient)
        return patient
    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nError while adding patient:")
        print(e)
        return None


def choose_patient(conn):
    cursor = conn.cursor()
    while True:
        line()
        print("SELECT PATIENT")
        line()
        print("1. Old Patient")
        print("2. New Patient")
        print("3. Back")
        choice = ask("Enter choice: ")
        if choice is None or choice == "3":
            return None
        if choice == "1":
            return select_old_patient(cursor)
        if choice == "2":
            return add_new_patient(conn)
        print("\nInvalid choice.")


# ========================= DOCTOR AND SLOT FUNCTIONS =========================
def get_next_appointment_id(cursor):
    cursor.execute("""
        SELECT NVL(MAX(TO_NUMBER(SUBSTR(APPOINTMENT_ID, 2))), 0) + 1
        FROM APPOINTMENT
        WHERE REGEXP_LIKE(APPOINTMENT_ID, '^A[0-9]+$')
    """)
    return f"A{int(cursor.fetchone()[0]):03d}"


def get_doctor(cursor, doctor_id):
    cursor.execute("""
        SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION, CONSULTATION_FEE,
               AVAILABLE_DAYS, AVAILABLE_FROM, AVAILABLE_TO, MAX_PATIENTS_PER_SLOT, STATUS
        FROM DOCTOR_MASTER
        WHERE UPPER(DOCTOR_ID) = UPPER(:did)
    """, {"did": doctor_id})
    return cursor.fetchone()


def get_all_active_doctors(cursor):
    cursor.execute("""
        SELECT DOCTOR_ID, DOCTOR_NAME, SPECIALIZATION, CONSULTATION_FEE,
               AVAILABLE_DAYS, AVAILABLE_FROM, AVAILABLE_TO, MAX_PATIENTS_PER_SLOT, STATUS
        FROM DOCTOR_MASTER
        WHERE UPPER(STATUS) = 'ACTIVE'
        ORDER BY DOCTOR_ID
    """)
    return cursor.fetchall()


def get_specializations(cursor):
    cursor.execute("""
        SELECT DISTINCT SPECIALIZATION
        FROM DOCTOR_MASTER
        WHERE UPPER(STATUS) = 'ACTIVE'
        ORDER BY SPECIALIZATION
    """)
    return [row[0] for row in cursor.fetchall()]


def doctor_matches_day(doctor, date_obj):
    day = get_day_name(date_obj)
    available_days = clean(doctor[4]).replace(" ", "").split(",")
    return day in available_days


def get_max_tokens(doctor):
    max_tokens = safe_int(doctor[7], 10)
    return max_tokens if max_tokens > 0 else 10


def get_used_tokens(cursor, doctor_id, date_obj):
    cursor.execute("""
        SELECT TOKEN_NO
        FROM APPOINTMENT
        WHERE UPPER(DOCTOR_ID) = UPPER(:did)
          AND TRUNC(APPOINTMENT_DATE) = TO_DATE(:adate, 'YYYY-MM-DD')
          AND UPPER(STATUS) IN ('BOOKED', 'COMPLETED')
        ORDER BY TOKEN_NO
    """, {"did": doctor_id, "adate": date_to_str(date_obj)})
    return [safe_int(row[0]) for row in cursor.fetchall()]


def calculate_time(doctor, token_no, date_obj):
    start_dt = parse_time_to_datetime(doctor[5], date_obj)
    if not start_dt:
        return None
    gap = 120 // get_max_tokens(doctor)
    appointment_dt = start_dt + timedelta(minutes=(token_no - 1) * gap)
    return appointment_dt.strftime("%I:%M %p")


def calculate_slot_datetime(doctor, token_no, date_obj):
    time_text = calculate_time(doctor, token_no, date_obj)
    if not time_text:
        return None
    return parse_time_to_datetime(time_text, date_obj)


def get_available_tokens(cursor, doctor, date_obj):
    max_tokens = get_max_tokens(doctor)
    used_tokens = set(get_used_tokens(cursor, doctor[0], date_obj))
    available_tokens = []
    for token in range(1, max_tokens + 1):
        if token in used_tokens:
            continue
        slot_dt = calculate_slot_datetime(doctor, token, date_obj)
        if not slot_dt:
            continue
        if date_obj == today_date() and slot_dt <= now_datetime():
            continue
        available_tokens.append(token)
    return available_tokens


def get_available_options(cursor, date_obj, specialization=None, doctor_search=None):
    if date_obj < today_date():
        return []
    doctors = get_all_active_doctors(cursor)
    options = []
    for doctor in doctors:
        if specialization and clean(doctor[2]).lower() != clean(specialization).lower():
            continue
        if doctor_search:
            search = clean(doctor_search).lower()
            if search not in clean(doctor[0]).lower() and search not in clean(doctor[1]).lower():
                continue
        if not doctor_matches_day(doctor, date_obj):
            continue
        available_tokens = get_available_tokens(cursor, doctor, date_obj)
        if not available_tokens:
            continue
        next_token = available_tokens[0]
        options.append({
            "date": date_obj, "doctor": doctor, "available_tokens": available_tokens,
            "next_token": next_token, "next_time": calculate_time(doctor, next_token, date_obj)
        })
    return options


def find_earliest_available_options(cursor, specialization=None, doctor_search=None, days_ahead=30):
    for i in range(days_ahead + 1):
        date_obj = today_date() + timedelta(days=i)
        options = get_available_options(cursor, date_obj, specialization, doctor_search)
        if options:
            return options
    return []


def suggest_specialization_by_reason(reason, available_specs):
    text = clean(reason).lower()
    gp_words = ["fever", "headache", "cold", "cough", "chest", "pain", "vomit", "body", "weakness"]
    ent_words = ["ear", "nose", "throat", "hearing", "tonsil", "sinus"]
    ortho_words = ["bone", "fracture", "knee", "joint", "back", "shoulder", "leg", "neck"]
    suggestions = []
    if any(word in text for word in ent_words):
        suggestions.append("ENT")
    if any(word in text for word in ortho_words):
        suggestions.append("Orthopedic")
    if any(word in text for word in gp_words):
        suggestions.append("General Physician")
    final_suggestions = []
    for spec in suggestions:
        for available in available_specs:
            if spec.lower() == clean(available).lower() and available not in final_suggestions:
                final_suggestions.append(available)
    return final_suggestions


def print_slot_options(options, title="AVAILABLE APPOINTMENT SLOTS"):
    if not options:
        print("\nNo available future slots found.")
        return
    print(f"\n{title}")
    line(150)
    print(f"{'No':<5}{'Date':<12}{'Day':<6}{'Doctor ID':<10}{'Doctor Name':<22}{'Specialization':<22}{'Fee':<10}{'Next Time':<12}{'Token':<7}{'Available':<10}")
    small_line(150)
    for i, option in enumerate(options, start=1):
        doctor = option["doctor"]
        date_obj = option["date"]
        fee = clean(doctor[3])
        print(f"{i:<5}{date_to_display(date_obj):<12}{get_day_name(date_obj):<6}{doctor[0]:<10}{doctor[1]:<22}{doctor[2]:<22}{fee:<10}{option['next_time']:<12}{option['next_token']:<7}{len(option['available_tokens']):<10}")
    line(150)


def print_token_options(cursor, doctor, date_obj):
    used_tokens = set(get_used_tokens(cursor, doctor[0], date_obj))
    available_tokens = set(get_available_tokens(cursor, doctor, date_obj))
    max_tokens = get_max_tokens(doctor)
    print(f"\nTOKEN DETAILS - {doctor[1]} ({doctor[0]}) on {date_to_display(date_obj)}")
    line(90)
    print(f"{'Token':<10}{'Time':<15}{'Status':<15}")
    small_line(90)
    for token in range(1, max_tokens + 1):
        time_text = calculate_time(doctor, token, date_obj)
        if token in used_tokens:
            status = "Booked"
        elif token in available_tokens:
            status = "Available"
        else:
            status = "Time Passed"
        print(f"{token:<10}{time_text:<15}{status:<15}")
    line(90)


def select_token(cursor, doctor, date_obj, suggested_token):
    while True:
        print_token_options(cursor, doctor, date_obj)
        choice = ask(f"\nPress Enter for suggested token {suggested_token}, enter token number, or type back: ", allow_empty=True)
        if choice is None:
            return None
        token = suggested_token if choice == "" else safe_int(choice, 0)
        available_tokens = set(get_available_tokens(cursor, doctor, date_obj))
        if token not in available_tokens:
            print("\nSelected token is not available. Please choose only Available token.")
            continue
        return token


def choose_from_slot_options(cursor, options):
    while True:
        print_slot_options(options)
        if not options:
            return None
        choice = ask("\nSelect appointment option number or type back: ")
        if choice is None:
            return None
        selected = safe_int(choice, 0)
        if selected < 1 or selected > len(options):
            print("\nInvalid option number.")
            continue
        option = options[selected - 1]
        doctor = option["doctor"]
        date_obj = option["date"]
        token = select_token(cursor, doctor, date_obj, option["next_token"])
        if token is None:
            continue
        appointment_time = calculate_time(doctor, token, date_obj)
        return {"doctor": doctor, "date": date_obj, "token": token, "time": appointment_time}


def choose_slot(conn, reason):
    cursor = conn.cursor()
    while True:
        line()
        print("FIND APPOINTMENT SLOT")
        line()
        print("1. Earliest Available Appointment")
        print("2. Appointment By Specialization")
        print("3. Appointment By Doctor")
        print("4. Appointment On Particular Date")
        print("5. Back")
        choice = ask("Enter choice: ")
        if choice is None or choice == "5":
            return None
        if choice == "1":
            options = find_earliest_available_options(cursor)
            return choose_from_slot_options(cursor, options)
        elif choice == "2":
            specs = get_specializations(cursor)
            if not specs:
                print("\nNo specializations found.")
                continue
            suggestions = suggest_specialization_by_reason(reason, specs)
            selected_spec = None
            if suggestions:
                print("\nSuggested Specialization based on reason:")
                for i, spec in enumerate(suggestions, start=1):
                    print(f"{i}. {spec}")
                print("0. Show all specializations")
                suggest_choice = ask("\nSelect suggested specialization or 0 for all: ")
                if suggest_choice is None:
                    continue
                suggest_no = safe_int(suggest_choice, -1)
                if 1 <= suggest_no <= len(suggestions):
                    selected_spec = suggestions[suggest_no - 1]
            if selected_spec is None:
                print("\nAvailable Specializations")
                small_line(60)
                for i, spec in enumerate(specs, start=1):
                    print(f"{i}. {spec}")
                print("0. Back")
                spec_choice = ask("\nSelect specialization number: ")
                if spec_choice is None or spec_choice == "0":
                    continue
                spec_no = safe_int(spec_choice, 0)
                if spec_no < 1 or spec_no > len(specs):
                    print("\nInvalid specialization number.")
                    continue
                selected_spec = specs[spec_no - 1]
            while True:
                print(f"\nSelected Specialization: {selected_spec}")
                print("1. Earliest available slot")
                print("2. Particular date")
                print("3. Back")
                sub = ask("Enter choice: ")
                if sub is None or sub == "3":
                    break
                if sub == "1":
                    return choose_from_slot_options(cursor, find_earliest_available_options(cursor, specialization=selected_spec))
                if sub == "2":
                    date_obj = ask_future_date("\nEnter Appointment Date (DD-MM-YYYY or YYYY-MM-DD): ")
                    if date_obj is None:
                        break
                    return choose_from_slot_options(cursor, get_available_options(cursor, date_obj, specialization=selected_spec))
                print("\nInvalid choice.")
        elif choice == "3":
            doctor_search = ask_required("\nEnter Doctor Name or Doctor ID: ")
            if doctor_search is None:
                continue
            while True:
                print("\nDoctor Search")
                print("1. Earliest available slot")
                print("2. Particular date")
                print("3. Back")
                sub = ask("Enter choice: ")
                if sub is None or sub == "3":
                    break
                if sub == "1":
                    return choose_from_slot_options(cursor, find_earliest_available_options(cursor, doctor_search=doctor_search))
                if sub == "2":
                    date_obj = ask_future_date("\nEnter Appointment Date (DD-MM-YYYY or YYYY-MM-DD): ")
                    if date_obj is None:
                        break
                    return choose_from_slot_options(cursor, get_available_options(cursor, date_obj, doctor_search=doctor_search))
                print("\nInvalid choice.")
        elif choice == "4":
            date_obj = ask_future_date("\nEnter Appointment Date (DD-MM-YYYY or YYYY-MM-DD): ")
            if date_obj is None:
                continue
            return choose_from_slot_options(cursor, get_available_options(cursor, date_obj))
        else:
            print("\nInvalid choice.")


# ========================= BOOKING =========================
def confirm_booking(patient, reason, slot):
    doctor = slot["doctor"]
    print("\nCONFIRM APPOINTMENT")
    line()
    print(f"Patient ID      : {patient[0]}")
    print(f"Patient Name    : {patient[1]}")
    print(f"Mobile          : {patient[4]}")
    print(f"Doctor          : {doctor[1]} ({doctor[0]})")
    print(f"Specialization  : {doctor[2]}")
    print(f"Consultation Fee: {doctor[3]}")
    print(f"Date            : {date_to_display(slot['date'])} ({get_day_name(slot['date'])})")
    print(f"Time            : {slot['time']}")
    print(f"Token No        : {slot['token']}")
    print(f"Reason          : {reason}")
    line()
    return ask_yes_no("Confirm booking? (yes/no): ")


def book_appointment(conn):
    cursor = conn.cursor()
    line()
    print("BOOK APPOINTMENT")
    line()
    patient = choose_patient(conn)
    if not patient:
        print("\nBooking cancelled.")
        return
    reason = ask_required("\nEnter Reason For Appointment: ")
    if reason is None:
        print("\nBooking cancelled.")
        return
    slot = choose_slot(conn, reason)
    if not slot:
        print("\nBooking cancelled.")
        return
    confirm = confirm_booking(patient, reason, slot)
    if not confirm:
        print("\nBooking cancelled before saving.")
        return
    appointment_id = get_next_appointment_id(cursor)
    doctor = slot["doctor"]
    try:
        cursor.execute("""
            INSERT INTO APPOINTMENT
            (APPOINTMENT_ID, PATIENT_ID, DOCTOR_ID, APPOINTMENT_DATE,
             APPOINTMENT_TIME, TOKEN_NO, BOOKING_DATE, REASON_FOR_VISIT, STATUS)
            VALUES
            (:aid, :pid, :did, TO_DATE(:adate, 'YYYY-MM-DD'),
             :atime, :token, SYSDATE, :reason, 'Booked')
        """, {
            "aid": appointment_id, "pid": patient[0], "did": doctor[0],
            "adate": date_to_str(slot["date"]), "atime": slot["time"],
            "token": slot["token"], "reason": reason
        })
        conn.commit()
        print("\nAppointment booked successfully.")
        line()
        print(f"Appointment ID : {appointment_id}")
        print(f"Patient        : {patient[1]} ({patient[0]})")
        print(f"Doctor         : {doctor[1]} ({doctor[2]})")
        print(f"Date           : {date_to_display(slot['date'])} ({get_day_name(slot['date'])})")
        print(f"Time           : {slot['time']}")
        print(f"Token No       : {slot['token']}")
        print(f"Reason         : {reason}")
        print("Status         : Booked")
        line()
    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nOracle error while booking appointment:")
        print(e)


# ========================= VIEW APPOINTMENTS =========================
def print_appointments(rows):
    if not rows:
        print("\nNo appointments found.")
        return
    line(160)
    print("APPOINTMENT DETAILS")
    line(160)
    print(f"{'AID':<8}{'PID':<8}{'Patient Name':<20}{'Mobile':<13}{'DID':<8}{'Doctor Name':<20}{'Spec':<20}{'Date':<12}{'Time':<10}{'Token':<7}{'Reason':<25}{'Status':<12}")
    small_line(160)
    for r in rows:
        print(f"{clean(r[0]):<8}{clean(r[1]):<8}{clean(r[2]):<20}{clean(r[3]):<13}{clean(r[4]):<8}{clean(r[5]):<20}{clean(r[6]):<20}{clean(r[7]):<12}{clean(r[8]):<10}{clean(r[9]):<7}{clean(r[10])[:24]:<25}{clean(r[11]):<12}")
    line(160)


def run_appointment_query(cursor, where_clause="", params=None):
    query = f"""
        SELECT a.APPOINTMENT_ID, a.PATIENT_ID, p.PATIENT_NAME, p.PHONE,
               a.DOCTOR_ID, d.DOCTOR_NAME, d.SPECIALIZATION,
               TO_CHAR(a.APPOINTMENT_DATE, 'DD-MM-YYYY'),
               a.APPOINTMENT_TIME, a.TOKEN_NO, a.REASON_FOR_VISIT, a.STATUS
        FROM APPOINTMENT a
        JOIN PATIENT_MASTER p ON a.PATIENT_ID = p.PATIENT_ID
        JOIN DOCTOR_MASTER d ON a.DOCTOR_ID = d.DOCTOR_ID
        {where_clause}
        ORDER BY a.APPOINTMENT_DATE, a.APPOINTMENT_TIME, a.TOKEN_NO
    """
    cursor.execute(query, params or {})
    print_appointments(cursor.fetchall())


def view_appointments(conn):
    cursor = conn.cursor()
    while True:
        line()
        print("VIEW APPOINTMENTS")
        line()
        print("1. View All")
        print("2. View by Date")
        print("3. View by Patient ID / Mobile")
        print("4. View by Doctor ID")
        print("5. View by Status")
        print("6. Today's Appointments")
        print("7. Tomorrow Appointments")
        print("8. Upcoming Appointments")
        print("9. Cancelled Appointments")
        print("10. Back")
        choice = ask("Enter choice: ")
        if choice is None or choice == "10":
            break
        if choice == "1":
            run_appointment_query(cursor)
            pause()
        elif choice == "2":
            date_obj = ask_future_date("\nEnter Appointment Date: ")
            if date_obj:
                run_appointment_query(cursor, "WHERE TRUNC(a.APPOINTMENT_DATE) = TO_DATE(:dt, 'YYYY-MM-DD')", {"dt": date_to_str(date_obj)})
            pause()
        elif choice == "3":
            value = ask_required("\nEnter Patient ID or Mobile: ")
            if value:
                run_appointment_query(cursor, "WHERE UPPER(a.PATIENT_ID)=UPPER(:v) OR p.PHONE=:v", {"v": value})
            pause()
        elif choice == "4":
            doctor_id = ask_required("\nEnter Doctor ID: ")
            if doctor_id:
                run_appointment_query(cursor, "WHERE UPPER(a.DOCTOR_ID)=UPPER(:did)", {"did": doctor_id})
            pause()
        elif choice == "5":
            status = ask_required("\nEnter Status (Booked/Completed/Cancelled): ")
            if status:
                run_appointment_query(cursor, "WHERE UPPER(a.STATUS)=UPPER(:status)", {"status": status})
            pause()
        elif choice == "6":
            run_appointment_query(cursor, "WHERE TRUNC(a.APPOINTMENT_DATE) = TRUNC(SYSDATE)")
            pause()
        elif choice == "7":
            run_appointment_query(cursor, "WHERE TRUNC(a.APPOINTMENT_DATE) = TRUNC(SYSDATE) + 1")
            pause()
        elif choice == "8":
            run_appointment_query(cursor, "WHERE TRUNC(a.APPOINTMENT_DATE) >= TRUNC(SYSDATE) AND UPPER(a.STATUS) = 'BOOKED'")
            pause()
        elif choice == "9":
            run_appointment_query(cursor, "WHERE UPPER(a.STATUS) = 'CANCELLED'")
            pause()
        else:
            print("\nInvalid choice.")


# ========================= UPDATE AND CANCEL =========================
def get_appointment_full(cursor, appointment_id):
    cursor.execute("""
        SELECT a.APPOINTMENT_ID, a.PATIENT_ID, p.PATIENT_NAME, p.PHONE,
               a.DOCTOR_ID, d.DOCTOR_NAME, d.SPECIALIZATION, d.CONSULTATION_FEE,
               TO_CHAR(a.APPOINTMENT_DATE, 'YYYY-MM-DD'),
               a.APPOINTMENT_TIME, a.TOKEN_NO, a.REASON_FOR_VISIT, a.STATUS
        FROM APPOINTMENT a
        JOIN PATIENT_MASTER p ON a.PATIENT_ID = p.PATIENT_ID
        JOIN DOCTOR_MASTER d ON a.DOCTOR_ID = d.DOCTOR_ID
        WHERE UPPER(a.APPOINTMENT_ID) = UPPER(:aid)
    """, {"aid": appointment_id})
    return cursor.fetchone()


def print_single_appointment(app):
    print("\nAPPOINTMENT DETAILS")
    line()
    print(f"Appointment ID  : {app[0]}")
    print(f"Patient         : {app[2]} ({app[1]})")
    print(f"Mobile          : {app[3]}")
    print(f"Doctor          : {app[5]} ({app[4]})")
    print(f"Specialization  : {app[6]}")
    print(f"Consultation Fee: {app[7]}")
    print(f"Date            : {app[8]}")
    print(f"Time            : {app[9]}")
    print(f"Token No        : {app[10]}")
    print(f"Reason          : {app[11]}")
    print(f"Status          : {app[12]}")
    line()


def search_appointments_for_action(cursor):
    while True:
        line()
        print("SEARCH APPOINTMENT")
        line()
        print("1. Search by Appointment ID")
        print("2. Search by Patient Mobile")
        print("3. Search by Patient ID")
        print("4. Back")
        choice = ask("Enter choice: ")
        if choice is None or choice == "4":
            return None
        if choice == "1":
            appointment_id = ask_required("\nEnter Appointment ID: ")
            if appointment_id is None:
                return None
            app = get_appointment_full(cursor, appointment_id)
            if not app:
                print("\nAppointment not found.")
                continue
            print_single_appointment(app)
            return app
        if choice in ["2", "3"]:
            value = ask_required("\nEnter Patient Mobile: " if choice == "2" else "\nEnter Patient ID: ")
            if value is None:
                return None
            where = "WHERE p.PHONE = :value" if choice == "2" else "WHERE UPPER(a.PATIENT_ID) = UPPER(:value)"
            query = f"""
                SELECT a.APPOINTMENT_ID, a.PATIENT_ID, p.PATIENT_NAME, p.PHONE,
                       a.DOCTOR_ID, d.DOCTOR_NAME, d.SPECIALIZATION,
                       TO_CHAR(a.APPOINTMENT_DATE, 'DD-MM-YYYY'),
                       a.APPOINTMENT_TIME, a.TOKEN_NO, a.REASON_FOR_VISIT, a.STATUS
                FROM APPOINTMENT a
                JOIN PATIENT_MASTER p ON a.PATIENT_ID = p.PATIENT_ID
                JOIN DOCTOR_MASTER d ON a.DOCTOR_ID = d.DOCTOR_ID
                {where}
                ORDER BY a.APPOINTMENT_DATE DESC, a.APPOINTMENT_TIME
            """
            cursor.execute(query, {"value": value})
            rows = cursor.fetchall()
            if not rows:
                print("\nNo appointments found.")
                continue
            print("\nMATCHING APPOINTMENTS")
            line(145)
            print(f"{'No':<5}{'AID':<8}{'Patient':<20}{'Mobile':<13}{'Doctor':<20}{'Spec':<20}{'Date':<12}{'Time':<10}{'Token':<7}{'Status':<12}")
            small_line(145)
            for i, r in enumerate(rows, start=1):
                print(f"{i:<5}{r[0]:<8}{r[2]:<20}{r[3]:<13}{r[5]:<20}{r[6]:<20}{r[7]:<12}{r[8]:<10}{r[9]:<7}{r[11]:<12}")
            print("0. Back")
            selected_text = ask("\nSelect appointment number: ")
            if selected_text is None or selected_text == "0":
                continue
            selected = safe_int(selected_text, 0)
            if selected < 1 or selected > len(rows):
                print("\nInvalid selection.")
                continue
            app = get_appointment_full(cursor, rows[selected - 1][0])
            print_single_appointment(app)
            return app
        print("\nInvalid choice.")


def update_appointment(conn):
    cursor = conn.cursor()
    app = search_appointments_for_action(cursor)
    if not app:
        return
    if clean(app[12]).upper() == "CANCELLED":
        print("\nCancelled appointment cannot be updated.")
        return
    while True:
        line()
        print("UPDATE APPOINTMENT")
        line()
        print("1. Reschedule Appointment")
        print("2. Update Reason For Visit")
        print("3. Update Status")
        print("4. Back")
        choice = ask("Enter choice: ")
        if choice is None or choice == "4":
            return
        if choice == "1":
            reason = clean(app[11]) or "General Consultation"
            slot = choose_slot(conn, reason)
            if not slot:
                return
            doctor = slot["doctor"]
            confirm = ask_yes_no("\nConfirm reschedule? (yes/no): ")
            if not confirm:
                print("\nReschedule cancelled.")
                return
            cursor.execute("""
                UPDATE APPOINTMENT
                SET DOCTOR_ID = :did, APPOINTMENT_DATE = TO_DATE(:adate, 'YYYY-MM-DD'),
                    APPOINTMENT_TIME = :atime, TOKEN_NO = :token
                WHERE UPPER(APPOINTMENT_ID) = UPPER(:aid)
            """, {"did": doctor[0], "adate": date_to_str(slot["date"]), "atime": slot["time"], "token": slot["token"], "aid": app[0]})
            conn.commit()
            print("\nAppointment rescheduled successfully.")
            return
        if choice == "2":
            new_reason = ask_required("\nEnter New Reason For Visit: ")
            if new_reason is None:
                return
            cursor.execute("UPDATE APPOINTMENT SET REASON_FOR_VISIT = :reason WHERE UPPER(APPOINTMENT_ID) = UPPER(:aid)", {"reason": new_reason, "aid": app[0]})
            conn.commit()
            print("\nReason updated successfully.")
            return
        if choice == "3":
            print("\nSelect New Status")
            print("1. Booked")
            print("2. Completed")
            print("3. Cancelled")
            print("4. Back")
            status_choice = ask("Enter choice: ")
            if status_choice is None or status_choice == "4":
                return
            status_map = {"1": "Booked", "2": "Completed", "3": "Cancelled"}
            if status_choice not in status_map:
                print("\nInvalid status.")
                continue
            confirm = ask_yes_no(f"Confirm status change to {status_map[status_choice]}? (yes/no): ")
            if not confirm:
                print("\nStatus update cancelled.")
                return
            cursor.execute("UPDATE APPOINTMENT SET STATUS = :status WHERE UPPER(APPOINTMENT_ID) = UPPER(:aid)", {"status": status_map[status_choice], "aid": app[0]})
            conn.commit()
            print("\nStatus updated successfully.")
            return
        print("\nInvalid choice.")


def cancel_appointment(conn):
    cursor = conn.cursor()
    app = search_appointments_for_action(cursor)
    if not app:
        return
    status = clean(app[12]).upper()
    if status == "CANCELLED":
        print("\nThis appointment is already cancelled.")
        return
    if status == "COMPLETED":
        print("\nCompleted appointment cannot be cancelled.")
        return
    confirm = ask_yes_no("\nAre you sure you want to cancel this appointment? (yes/no): ")
    if not confirm:
        print("\nCancel operation stopped.")
        return
    cursor.execute("UPDATE APPOINTMENT SET STATUS = 'Cancelled' WHERE UPPER(APPOINTMENT_ID) = UPPER(:aid)", {"aid": app[0]})
    conn.commit()
    print("\nAppointment cancelled successfully.")


# ========================= SLOT STATUS =========================
def check_slot_status(conn):
    cursor = conn.cursor()
    date_obj = ask_future_date("\nEnter Date (DD-MM-YYYY or YYYY-MM-DD): ")
    if date_obj is None:
        return
    options = get_available_options(cursor, date_obj)
    print_slot_options(options, f"AVAILABLE FUTURE SLOTS FOR {date_to_display(date_obj)}")
    doctor_id = ask("\nEnter Doctor ID to view token details or press Enter to skip: ", allow_empty=True)
    if doctor_id is None or doctor_id == "":
        return
    doctor = get_doctor(cursor, doctor_id)
    if not doctor:
        print("\nDoctor not found.")
        return
    print_token_options(cursor, doctor, date_obj)


# ========================= MAIN MENU =========================
def appointment_management_menu():
    conn = get_connection()
    if conn is None:
        return
    print("\nConnected to Oracle Database successfully.")
    while True:
        line()
        print("APPOINTMENT MANAGEMENT")
        line()
        print("1. Book Appointment")
        print("2. View Appointments")
        print("3. Update Appointment")
        print("4. Cancel Appointment")
        print("5. Check Doctor Slot Status")
        print("6. Exit")
        choice = ask("Enter choice: ")
        if choice is None or choice == "6":
            print("\nExiting Appointment Management.")
            break
        try:
            if choice == "1":
                book_appointment(conn)
                pause()
            elif choice == "2":
                view_appointments(conn)
            elif choice == "3":
                update_appointment(conn)
                pause()
            elif choice == "4":
                cancel_appointment(conn)
                pause()
            elif choice == "5":
                check_slot_status(conn)
                pause()
            else:
                print("\nInvalid choice.")
        except oracledb.DatabaseError as e:
            conn.rollback()
            print("\nOracle Database Error:")
            print(e)
            pause()
        except Exception as e:
            conn.rollback()
            print("\nUnexpected Error:")
            print(e)
            pause()
    conn.close()


if __name__ == "__main__":
    appointment_management_menu()
