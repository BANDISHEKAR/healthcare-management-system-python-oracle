"""Main menu for the Hospital Management System."""

from modules.doctor.doctor_management import doctor_menu
from modules.patient.patient_management import patient_management
from modules.appointment.appointment import appointment_management_menu
from modules.consultation.consultation import consultation_management_menu
from modules.billing.billing import billing_management_menu
from modules.reports.reports import reports_management_menu
from modules.import_export.import_export import import_export_menu


def line(size=80):
    print("=" * size)


def main():
    while True:
        line()
        print("HOSPITAL MANAGEMENT SYSTEM")
        line()
        print("1. Doctor Management")
        print("2. Patient Management")
        print("3. Appointment Management")
        print("4. Consultation Management")
        print("5. Billing Management")
        print("6. Reports Management")
        print("7. Import / Export")
        print("8. Exit")

        choice = input("Enter your choice: ").strip()

        if choice == "1":
            doctor_menu()
        elif choice == "2":
            patient_management()
        elif choice == "3":
            appointment_management_menu()
        elif choice == "4":
            consultation_management_menu()
        elif choice == "5":
            billing_management_menu()
        elif choice == "6":
            reports_management_menu()
        elif choice == "7":
            import_export_menu()
        elif choice == "8":
            print("Thank you for using Hospital Management System.")
            break
        else:
            print("Invalid choice. Please enter 1 to 8.")


if __name__ == "__main__":
    main()
