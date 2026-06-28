"""
BILLING MANAGEMENT MODULE - MOBILE NUMBER FLOW
==============================================

Flow:
1. Generate bill
   - Enter patient mobile number
   - Show completed consultations for that mobile number without bill
   - Select appointment by number
   - Enter medicine charges, test charges, discount
   - Save bill
2. View bills
   - View all
   - View by patient mobile
   - View by bill ID
   - View by date
3. Update payment status
   - Search by patient mobile or bill ID
   - Update Paid / Unpaid / Pending and payment mode
4. Update bill charges
   - Search by patient mobile or bill ID
   - Update medicine charges, test charges, discount

Notes:
- This file uses the same connection details as the CONSULTATION module.
- Patient selection is mainly based on mobile number instead of asking IDs.
- It supports common BILLING table column names like TOTAL_AMOUNT or NET_AMOUNT.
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


def format_date(value):
    if value is None:
        return "-"
    if hasattr(value, "strftime"):
        return value.strftime("%d-%m-%Y")
    return str(value)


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


def input_amount(prompt, allow_empty=False, default=0.0):
    while True:
        value = ask(prompt, allow_empty=allow_empty)
        if value is None:
            return None
        if value == "" and allow_empty:
            return float(default)
        try:
            amount = float(value)
            if amount < 0:
                print("Amount cannot be negative.")
                continue
            return amount
        except ValueError:
            print("Enter a valid amount. Example: 500 or 500.50")


def input_mobile(prompt="Enter Patient Mobile Number: "):
    while True:
        mobile = ask_required(prompt)
        if mobile is None:
            return None
        if mobile.isdigit() and len(mobile) == 10:
            return mobile
        print("Enter a valid 10 digit mobile number.")


# =========================
# TABLE / COLUMN HELPERS
# =========================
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
    columns = get_table_columns(conn, "BILLING")

    return {
        "bill_id": pick_column(columns, "BILL_ID"),
        "appointment_id": pick_column(columns, "APPOINTMENT_ID"),
        "bill_date": pick_column(columns, "BILL_DATE"),
        "consultation_fee": pick_column(columns, "CONSULTATION_FEE", "DOCTOR_FEE"),
        "medicine_charges": pick_column(columns, "MEDICINE_CHARGES", "MEDICINE_AMOUNT", "MEDICAL_CHARGES"),
        "test_charges": pick_column(columns, "TEST_CHARGES", "LAB_CHARGES", "TEST_AMOUNT"),
        "discount": pick_column(columns, "DISCOUNT", "DISCOUNT_AMOUNT"),
        "total_amount": pick_column(columns, "TOTAL_AMOUNT", "NET_AMOUNT", "BILL_AMOUNT"),
        "payment_status": pick_column(columns, "PAYMENT_STATUS", "STATUS"),
        "payment_mode": pick_column(columns, "PAYMENT_MODE", "MODE_OF_PAYMENT"),
        "payment_date": pick_column(columns, "PAYMENT_DATE"),
        "all_columns": columns,
    }


def ensure_required_billing_columns(colmap):
    required = ["bill_id", "appointment_id"]
    missing = [key for key in required if not colmap.get(key)]
    if missing:
        print("\nBILLING table is missing required columns:")
        for key in missing:
            print("-", key.upper())
        return False
    return True


# =========================
# ID GENERATION
# =========================
def generate_bill_id(conn):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT NVL(MAX(TO_NUMBER(SUBSTR(BILL_ID, 2))), 0) + 1
        FROM BILLING
        WHERE REGEXP_LIKE(BILL_ID, '^B[0-9]+$')
        """
    )
    return "B" + str(int(cursor.fetchone()[0])).zfill(3)


# =========================
# FETCH APPOINTMENTS FOR BILLING
# =========================
def fetch_completed_consultations_without_bill(conn, mobile):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT
            a.APPOINTMENT_ID,
            p.PATIENT_ID,
            p.PATIENT_NAME,
            p.PHONE,
            a.APPOINTMENT_DATE,
            a.APPOINTMENT_TIME,
            a.TOKEN_NO,
            d.DOCTOR_ID,
            d.DOCTOR_NAME,
            d.SPECIALIZATION,
            NVL(d.CONSULTATION_FEE, 0) AS CONSULTATION_FEE,
            c.CONSULTATION_ID,
            c.CONSULTATION_STATUS,
            a.STATUS
        FROM APPOINTMENT a
        JOIN PATIENT_MASTER p ON a.PATIENT_ID = p.PATIENT_ID
        JOIN DOCTOR_MASTER d ON a.DOCTOR_ID = d.DOCTOR_ID
        JOIN CONSULTATION c ON a.APPOINTMENT_ID = c.APPOINTMENT_ID
        WHERE p.PHONE = :mobile
          AND UPPER(c.CONSULTATION_STATUS) = 'COMPLETED'
          AND UPPER(a.STATUS) = 'COMPLETED'
          AND NOT EXISTS (
                SELECT 1
                FROM BILLING b
                WHERE b.APPOINTMENT_ID = a.APPOINTMENT_ID
          )
        ORDER BY a.APPOINTMENT_DATE, a.APPOINTMENT_TIME, a.TOKEN_NO
        """,
        {"mobile": mobile},
    )
    return cursor.fetchall()


def print_completed_consultation_list(rows):
    if not rows:
        print("\nNo completed consultation found for billing.")
        print("Possible reasons:")
        print("1. Mobile number is wrong.")
        print("2. Consultation is not completed yet.")
        print("3. Bill is already generated.")
        return

    line(160)
    print("COMPLETED CONSULTATIONS READY FOR BILLING")
    line(160)
    print(
        f"{'No':<5}{'APPT':<8}{'PAT_ID':<8}{'PATIENT':<22}{'MOBILE':<13}"
        f"{'DATE':<12}{'TIME':<10}{'TOKEN':<7}{'DOCTOR':<22}{'SPECIALIZATION':<18}{'FEE':>10}"
    )
    small_line(160)

    for i, row in enumerate(rows, start=1):
        print(
            f"{i:<5}{row[0]:<8}{row[1]:<8}{show_value(row[2])[:21]:<22}{show_value(row[3]):<13}"
            f"{format_date(row[4]):<12}{show_value(row[5]):<10}{show_value(row[6]):<7}"
            f"{show_value(row[8])[:21]:<22}{show_value(row[9])[:17]:<18}{float(row[10] or 0):>10.2f}"
        )

    line(160)


def select_completed_consultation(rows):
    print_completed_consultation_list(rows)
    if not rows:
        return None

    print("Select by number. Type back/cancel to return.")
    while True:
        value = ask("\nSelect consultation: ")
        if value is None:
            return None
        if value.isdigit():
            number = int(value)
            if 1 <= number <= len(rows):
                return rows[number - 1]
        print("Invalid selection. Enter a valid list number.")


# =========================
# BILL FETCH / DISPLAY
# =========================
def build_bill_select_query(conn, where_clause=""):
    colmap = billing_column_map(conn)

    bill_id = colmap["bill_id"] or "BILL_ID"
    appointment_id = colmap["appointment_id"] or "APPOINTMENT_ID"

    def expr(key):
        column = colmap.get(key)
        return f"b.{column}" if column else "NULL"

    query = f"""
        SELECT
            b.{bill_id} AS BILL_ID,
            b.{appointment_id} AS APPOINTMENT_ID,
            p.PATIENT_ID,
            p.PATIENT_NAME,
            p.PHONE,
            d.DOCTOR_ID,
            d.DOCTOR_NAME,
            d.SPECIALIZATION,
            {expr("bill_date")} AS BILL_DATE,
            a.APPOINTMENT_DATE,
            NVL({expr("consultation_fee")}, 0) AS CONSULTATION_FEE,
            NVL({expr("medicine_charges")}, 0) AS MEDICINE_CHARGES,
            NVL({expr("test_charges")}, 0) AS TEST_CHARGES,
            NVL({expr("discount")}, 0) AS DISCOUNT,
            NVL({expr("total_amount")}, 0) AS TOTAL_AMOUNT,
            {expr("payment_status")} AS PAYMENT_STATUS,
            {expr("payment_mode")} AS PAYMENT_MODE,
            {expr("payment_date")} AS PAYMENT_DATE
        FROM BILLING b
        JOIN APPOINTMENT a ON b.{appointment_id} = a.APPOINTMENT_ID
        JOIN PATIENT_MASTER p ON a.PATIENT_ID = p.PATIENT_ID
        JOIN DOCTOR_MASTER d ON a.DOCTOR_ID = d.DOCTOR_ID
        {where_clause}
        ORDER BY b.{bill_id}
    """
    return query, colmap


def fetch_bills(conn, where_clause="", params=None):
    params = params or {}
    query, _ = build_bill_select_query(conn, where_clause)
    cursor = conn.cursor()
    cursor.execute(query, params)
    return cursor.fetchall()


def print_bill_rows(rows):
    if not rows:
        print("\nNo bill records found.")
        return

    line(180)
    print("BILLING RECORDS")
    line(180)
    print(
        f"{'No':<5}{'BILL':<8}{'APPT':<8}{'PATIENT':<22}{'MOBILE':<13}{'DOCTOR':<22}"
        f"{'BILL DATE':<12}{'CONS FEE':>10}{'MED':>10}{'TEST':>10}{'DISC':>10}{'TOTAL':>12}{'STATUS':<12}{'MODE':<12}{'PAY DATE':<12}"
    )
    small_line(180)

    for i, row in enumerate(rows, start=1):
        print(
            f"{i:<5}{row[0]:<8}{row[1]:<8}{show_value(row[3])[:21]:<22}{show_value(row[4]):<13}"
            f"{show_value(row[6])[:21]:<22}{format_date(row[8]):<12}"
            f"{float(row[10] or 0):>10.2f}{float(row[11] or 0):>10.2f}{float(row[12] or 0):>10.2f}"
            f"{float(row[13] or 0):>10.2f}{float(row[14] or 0):>12.2f}"
            f"{show_value(row[15]):<12}{show_value(row[16]):<12}{format_date(row[17]):<12}"
        )

    line(180)


def print_bill_details(row):
    print("\nBILL DETAILS")
    line()
    print(f"Bill ID          : {row[0]}")
    print(f"Appointment ID   : {row[1]}")
    print(f"Patient          : {row[3]} ({row[2]})")
    print(f"Mobile           : {row[4]}")
    print(f"Doctor           : {row[6]} ({row[5]})")
    print(f"Specialization   : {row[7]}")
    print(f"Bill Date        : {format_date(row[8])}")
    print(f"Appointment Date : {format_date(row[9])}")
    print(f"Consultation Fee : {float(row[10] or 0):.2f}")
    print(f"Medicine Charges : {float(row[11] or 0):.2f}")
    print(f"Test Charges     : {float(row[12] or 0):.2f}")
    print(f"Discount         : {float(row[13] or 0):.2f}")
    print(f"Total Amount     : {float(row[14] or 0):.2f}")
    print(f"Payment Status   : {show_value(row[15])}")
    print(f"Payment Mode     : {show_value(row[16])}")
    print(f"Payment Date     : {format_date(row[17])}")
    line()


def select_bill(rows):
    print_bill_rows(rows)
    if not rows:
        return None

    print("You can select by number or Bill ID. Type back/cancel to return.")
    while True:
        value = ask("\nSelect bill: ")
        if value is None:
            return None

        if value.isdigit():
            number = int(value)
            if 1 <= number <= len(rows):
                return rows[number - 1]

        for row in rows:
            if value.upper() == str(row[0]).upper():
                return row

        print("Invalid selection. Enter list number or Bill ID.")


# =========================
# BILL INSERT / UPDATE
# =========================
def bill_already_exists(conn, appointment_id):
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT BILL_ID
        FROM BILLING
        WHERE APPOINTMENT_ID = :appointment_id
        """,
        {"appointment_id": appointment_id},
    )
    return cursor.fetchone()


def insert_bill(conn, selected_row, bill_data):
    colmap = billing_column_map(conn)
    if not ensure_required_billing_columns(colmap):
        return False

    bill_id = generate_bill_id(conn)
    appointment_id = selected_row[0]

    existing = bill_already_exists(conn, appointment_id)
    if existing:
        print(f"\nBill already generated for this appointment. Bill ID: {existing[0]}")
        return False

    insert_columns = []
    insert_values = []
    params = {}

    def add_bind(key, value):
        column = colmap.get(key)
        if column:
            bind_name = key
            insert_columns.append(column)
            insert_values.append(f":{bind_name}")
            params[bind_name] = value

    def add_expression(key, expression):
        column = colmap.get(key)
        if column:
            insert_columns.append(column)
            insert_values.append(expression)

    add_bind("bill_id", bill_id)
    add_bind("appointment_id", appointment_id)
    add_expression("bill_date", "SYSDATE")
    add_bind("consultation_fee", bill_data["consultation_fee"])
    add_bind("medicine_charges", bill_data["medicine_charges"])
    add_bind("test_charges", bill_data["test_charges"])
    add_bind("discount", bill_data["discount"])
    add_bind("total_amount", bill_data["total_amount"])
    add_bind("payment_status", bill_data["payment_status"])
    add_bind("payment_mode", bill_data["payment_mode"])

    if bill_data["payment_status"].upper() == "PAID":
        add_expression("payment_date", "SYSDATE")
    else:
        add_expression("payment_date", "NULL")

    sql = f"""
        INSERT INTO BILLING ({', '.join(insert_columns)})
        VALUES ({', '.join(insert_values)})
    """

    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        conn.commit()
        print("\nBill generated successfully.")
        print(f"Bill ID      : {bill_id}")
        print(f"Total Amount : {bill_data['total_amount']:.2f}")
        return True
    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nError while generating bill:")
        print(e)
        return False


def update_bill_amounts(conn, bill_id, consultation_fee, medicine_charges, test_charges, discount):
    colmap = billing_column_map(conn)
    total_amount = consultation_fee + medicine_charges + test_charges - discount

    if total_amount < 0:
        print("\nDiscount cannot be greater than total charges.")
        return False

    set_parts = []
    params = {"bill_id": bill_id}

    def add_set(key, bind_name, value):
        column = colmap.get(key)
        if column:
            set_parts.append(f"{column} = :{bind_name}")
            params[bind_name] = value

    add_set("consultation_fee", "consultation_fee", consultation_fee)
    add_set("medicine_charges", "medicine_charges", medicine_charges)
    add_set("test_charges", "test_charges", test_charges)
    add_set("discount", "discount", discount)
    add_set("total_amount", "total_amount", total_amount)

    if not set_parts:
        print("\nNo amount columns found in BILLING table.")
        return False

    sql = f"UPDATE BILLING SET {', '.join(set_parts)} WHERE {colmap['bill_id']} = :bill_id"

    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        conn.commit()
        print("\nBill charges updated successfully.")
        print(f"Updated Total Amount: {total_amount:.2f}")
        return True
    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nError while updating bill charges:")
        print(e)
        return False


def update_payment(conn, bill_id, payment_status, payment_mode):
    colmap = billing_column_map(conn)
    if not colmap.get("bill_id"):
        print("\nBILL_ID column not found in BILLING table.")
        return False

    set_parts = []
    params = {"bill_id": bill_id}

    if colmap.get("payment_status"):
        set_parts.append(f"{colmap['payment_status']} = :payment_status")
        params["payment_status"] = payment_status

    if colmap.get("payment_mode"):
        set_parts.append(f"{colmap['payment_mode']} = :payment_mode")
        params["payment_mode"] = payment_mode

    if colmap.get("payment_date"):
        if payment_status.upper() == "PAID":
            set_parts.append(f"{colmap['payment_date']} = SYSDATE")
        else:
            set_parts.append(f"{colmap['payment_date']} = NULL")

    if not set_parts:
        print("\nPayment columns not found in BILLING table.")
        return False

    sql = f"UPDATE BILLING SET {', '.join(set_parts)} WHERE {colmap['bill_id']} = :bill_id"

    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        conn.commit()
        print("\nPayment status updated successfully.")
        return True
    except oracledb.DatabaseError as e:
        conn.rollback()
        print("\nError while updating payment status:")
        print(e)
        return False


# =========================
# GENERATE BILL
# =========================
def generate_bill(conn):
    line()
    print("GENERATE BILL")
    line()
    print("Enter patient mobile number to show completed consultations.")
    print("Type back/cancel anytime to return.")

    mobile = input_mobile()
    if mobile is None:
        return

    rows = fetch_completed_consultations_without_bill(conn, mobile)
    selected = select_completed_consultation(rows)
    if not selected:
        return

    consultation_fee = float(selected[10] or 0)

    print("\nBILL AMOUNT ENTRY")
    line()
    print(f"Patient          : {selected[2]} ({selected[1]})")
    print(f"Mobile           : {selected[3]}")
    print(f"Doctor           : {selected[8]} ({selected[7]})")
    print(f"Specialization   : {selected[9]}")
    print(f"Consultation Fee : {consultation_fee:.2f}")

    medicine_charges = input_amount("Medicine Charges (press Enter for 0): ", allow_empty=True, default=0.0)
    if medicine_charges is None:
        return

    test_charges = input_amount("Test Charges (press Enter for 0): ", allow_empty=True, default=0.0)
    if test_charges is None:
        return

    discount = input_amount("Discount Amount (press Enter for 0): ", allow_empty=True, default=0.0)
    if discount is None:
        return

    total_amount = consultation_fee + medicine_charges + test_charges - discount
    if total_amount < 0:
        print("\nDiscount cannot be greater than total charges. Bill not generated.")
        return

    payment_status, payment_mode = ask_payment_status_and_mode()
    if payment_status is None:
        return

    print("\nCONFIRM BILL")
    line()
    print(f"Appointment ID   : {selected[0]}")
    print(f"Patient          : {selected[2]}")
    print(f"Mobile           : {selected[3]}")
    print(f"Consultation Fee : {consultation_fee:.2f}")
    print(f"Medicine Charges : {medicine_charges:.2f}")
    print(f"Test Charges     : {test_charges:.2f}")
    print(f"Discount         : {discount:.2f}")
    print(f"Total Amount     : {total_amount:.2f}")
    print(f"Payment Status   : {payment_status}")
    print(f"Payment Mode     : {show_value(payment_mode)}")
    line()

    confirm = ask_yes_no("Generate bill? (yes/no): ")
    if not confirm:
        print("\nBill not generated.")
        return

    bill_data = {
        "consultation_fee": consultation_fee,
        "medicine_charges": medicine_charges,
        "test_charges": test_charges,
        "discount": discount,
        "total_amount": total_amount,
        "payment_status": payment_status,
        "payment_mode": payment_mode,
    }
    insert_bill(conn, selected, bill_data)


# =========================
# PAYMENT HELPERS
# =========================
def ask_payment_status_and_mode():
    while True:
        print("""
Payment Status
1. Paid
2. Unpaid
3. Pending
4. Back
""")
        choice = ask("Enter choice: ")
        if choice is None or choice == "4":
            return None, None

        status_map = {
            "1": "Paid",
            "2": "Unpaid",
            "3": "Pending",
        }

        if choice not in status_map:
            print("Invalid choice.")
            continue

        status = status_map[choice]
        mode = None

        if status == "Paid":
            while True:
                print("""
Payment Mode
1. Cash
2. UPI
3. Card
4. Online
5. Insurance
6. Other
7. Back
""")
                mode_choice = ask("Enter choice: ")
                if mode_choice is None or mode_choice == "7":
                    return None, None

                mode_map = {
                    "1": "Cash",
                    "2": "UPI",
                    "3": "Card",
                    "4": "Online",
                    "5": "Insurance",
                    "6": "Other",
                }

                if mode_choice in mode_map:
                    mode = mode_map[mode_choice]
                    break

                print("Invalid payment mode.")

        return status, mode


# =========================
# SEARCH BILL
# =========================
def search_bill(conn):
    while True:
        print("""
================ SEARCH BILL ================
1. Search by Patient Mobile
2. Search by Bill ID
3. Search by Appointment ID
4. Back
=============================================
""")
        choice = ask("Enter choice: ")

        if choice is None or choice == "4":
            return None

        if choice == "1":
            mobile = input_mobile()
            if mobile is None:
                return None
            rows = fetch_bills(conn, "WHERE p.PHONE = :mobile", {"mobile": mobile})

        elif choice == "2":
            bill_id = ask_required("Enter Bill ID: ")
            if bill_id is None:
                return None
            rows = fetch_bills(conn, "WHERE UPPER(b.BILL_ID) = UPPER(:bill_id)", {"bill_id": bill_id})

        elif choice == "3":
            appointment_id = ask_required("Enter Appointment ID: ")
            if appointment_id is None:
                return None
            rows = fetch_bills(
                conn,
                "WHERE UPPER(b.APPOINTMENT_ID) = UPPER(:appointment_id)",
                {"appointment_id": appointment_id},
            )

        else:
            print("Invalid choice.")
            continue

        selected = select_bill(rows)
        if selected:
            return selected


# =========================
# VIEW BILLS
# =========================
def view_bills(conn):
    while True:
        print("""
================ VIEW BILLS ================
1. View All Bills
2. View by Patient Mobile
3. View by Bill ID
4. View by Date
5. Back
============================================
""")
        choice = ask("Enter choice: ")

        if choice is None or choice == "5":
            return

        if choice == "1":
            rows = fetch_bills(conn)
            print_bill_rows(rows)
            pause()

        elif choice == "2":
            mobile = input_mobile()
            if mobile is None:
                continue
            rows = fetch_bills(conn, "WHERE p.PHONE = :mobile", {"mobile": mobile})
            print_bill_rows(rows)
            pause()

        elif choice == "3":
            bill_id = ask_required("Enter Bill ID: ")
            if bill_id is None:
                continue
            rows = fetch_bills(conn, "WHERE UPPER(b.BILL_ID) = UPPER(:bill_id)", {"bill_id": bill_id})
            print_bill_rows(rows)
            pause()

        elif choice == "4":
            date_value = input_date("Enter Bill Date (DD-MM-YYYY): ")
            if date_value is None:
                continue
            rows = fetch_bills(
                conn,
                "WHERE TRUNC(b.BILL_DATE) = TO_DATE(:bill_date, 'DD-MM-YYYY')",
                {"bill_date": date_value},
            )
            print_bill_rows(rows)
            pause()

        else:
            print("Invalid choice.")


# =========================
# UPDATE PAYMENT STATUS
# =========================
def update_payment_status(conn):
    selected = search_bill(conn)
    if not selected:
        return

    print_bill_details(selected)
    payment_status, payment_mode = ask_payment_status_and_mode()
    if payment_status is None:
        return

    print("\nCONFIRM PAYMENT UPDATE")
    line()
    print(f"Bill ID        : {selected[0]}")
    print(f"Patient        : {selected[3]}")
    print(f"Mobile         : {selected[4]}")
    print(f"Total Amount   : {float(selected[14] or 0):.2f}")
    print(f"New Status     : {payment_status}")
    print(f"Payment Mode   : {show_value(payment_mode)}")
    line()

    confirm = ask_yes_no("Update payment status? (yes/no): ")
    if not confirm:
        print("\nPayment status not updated.")
        return

    update_payment(conn, selected[0], payment_status, payment_mode)


# =========================
# UPDATE BILL CHARGES
# =========================
def update_bill_charges(conn):
    selected = search_bill(conn)
    if not selected:
        return

    print_bill_details(selected)
    print("\nEnter new amounts. Press Enter to keep old amount.")

    old_consultation_fee = float(selected[10] or 0)
    old_medicine_charges = float(selected[11] or 0)
    old_test_charges = float(selected[12] or 0)
    old_discount = float(selected[13] or 0)

    consultation_fee = input_amount(
        f"Consultation Fee [{old_consultation_fee:.2f}]: ",
        allow_empty=True,
        default=old_consultation_fee,
    )
    if consultation_fee is None:
        return

    medicine_charges = input_amount(
        f"Medicine Charges [{old_medicine_charges:.2f}]: ",
        allow_empty=True,
        default=old_medicine_charges,
    )
    if medicine_charges is None:
        return

    test_charges = input_amount(
        f"Test Charges [{old_test_charges:.2f}]: ",
        allow_empty=True,
        default=old_test_charges,
    )
    if test_charges is None:
        return

    discount = input_amount(
        f"Discount [{old_discount:.2f}]: ",
        allow_empty=True,
        default=old_discount,
    )
    if discount is None:
        return

    total_amount = consultation_fee + medicine_charges + test_charges - discount
    if total_amount < 0:
        print("\nDiscount cannot be greater than total charges.")
        return

    print("\nCONFIRM BILL CHARGES UPDATE")
    line()
    print(f"Bill ID          : {selected[0]}")
    print(f"Patient          : {selected[3]}")
    print(f"Consultation Fee : {consultation_fee:.2f}")
    print(f"Medicine Charges : {medicine_charges:.2f}")
    print(f"Test Charges     : {test_charges:.2f}")
    print(f"Discount         : {discount:.2f}")
    print(f"New Total Amount : {total_amount:.2f}")
    line()

    confirm = ask_yes_no("Update bill charges? (yes/no): ")
    if not confirm:
        print("\nBill charges not updated.")
        return

    update_bill_amounts(conn, selected[0], consultation_fee, medicine_charges, test_charges, discount)


# =========================
# MAIN MENU
# =========================
def billing_management_menu():
    conn = get_connection()
    if conn is None:
        return

    try:
        colmap = billing_column_map(conn)
        if not ensure_required_billing_columns(colmap):
            return

        while True:
            print("""
================ BILLING MANAGEMENT ================
1. Generate Bill using Patient Mobile
2. View Bills
3. Update Payment Status
4. Update Bill Charges
5. Back / Exit
====================================================
""")
            choice = ask("Enter choice: ")

            if choice is None or choice == "5":
                print("Back to Main Menu.")
                break

            elif choice == "1":
                generate_bill(conn)
                pause()

            elif choice == "2":
                view_bills(conn)

            elif choice == "3":
                update_payment_status(conn)
                pause()

            elif choice == "4":
                update_bill_charges(conn)
                pause()

            else:
                print("Invalid choice. Please try again.")

    finally:
        conn.close()


if __name__ == "__main__":
    billing_management_menu()
