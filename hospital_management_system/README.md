# Hospital Management System

A Python CLI Hospital Management System using Oracle Database.

## Modules

1. Doctor Management
2. Patient Management
3. Appointment Management
4. Consultation Management
5. Billing Management
6. Reports Management
7. Import / Export

## Project Structure

```text
hospital_management_system/
├── main.py
├── requirements.txt
├── README.md
├── config/
│   └── db_connection.py
├── modules/
│   ├── doctor/
│   ├── patient/
│   ├── appointment/
│   ├── consultation/
│   ├── billing/
│   ├── reports/
│   └── import_export/
├── database/
│   ├── schema.sql
│   └── sample_data.sql
├── sample_files/
│   ├── test_patient_import.csv
│   └── sample_patient_export.json
└── file_outputs/
```

## Database Connection

The Oracle DB connection is inside:

```text
config/db_connection.py
```

Current values are already added there as requested. No `.env` or `.env.example` file is used in this project.

## Setup

```bash
pip install -r requirements.txt
python main.py
```

## Database Setup

Run these files in Oracle SQL Developer if you need to recreate the tables:

```text
database/schema.sql
database/sample_data.sql
```

## Important GitHub Note

Your database username, password, and DSN are included in `config/db_connection.py` because this version was requested without `.env` files. Do not push this repository as public unless you remove or change those details.
