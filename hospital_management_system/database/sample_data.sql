-- Hospital Management System Sample Data

INSERT INTO DOCTOR_MASTER VALUES ('D001','Rajesh Kumar','General Physician','9000000001','rajesh.kumar@example.com',10,500,'Mon,Tue,Wed,Thu,Fri,Sat','09:00 AM','11:00 AM',10,'Active');
INSERT INTO DOCTOR_MASTER VALUES ('D002','Priya Sharma','ENT','9000000002','priya.sharma@example.com',8,600,'Mon,Wed,Fri','10:00 AM','12:00 PM',10,'Active');
INSERT INTO DOCTOR_MASTER VALUES ('D003','Arjun Reddy','Orthopedic','9000000003','arjun.reddy@example.com',12,700,'Tue,Thu,Sat','10:00 AM','12:00 PM',10,'Active');
INSERT INTO DOCTOR_MASTER VALUES ('D004','Kavya Rao','General Physician','9000000004','kavya.rao@example.com',7,500,'Mon,Tue,Wed,Thu,Fri,Sat','06:00 PM','08:00 PM',10,'Active');

INSERT INTO PATIENT_MASTER VALUES ('P001','Ravi Kumar',28,'Male','9000000101','ravi.kumar@example.com','MG Road','Bengaluru','O+','9000001101',SYSDATE);
INSERT INTO PATIENT_MASTER VALUES ('P002','Sneha Reddy',24,'Female','9000000102',NULL,'BTM Layout','Bengaluru','A+','9000001102',SYSDATE);
INSERT INTO PATIENT_MASTER VALUES ('P003','Arun Naidu',35,'Male','9000000103','arun.naidu@example.com','Indiranagar','Bengaluru',NULL,'9000001103',SYSDATE);

INSERT INTO APPOINTMENT VALUES ('A001','P001','D001',TRUNC(SYSDATE),'09:00 AM',1,SYSDATE,'Fever','Completed');
INSERT INTO APPOINTMENT VALUES ('A002','P002','D002',TRUNC(SYSDATE),'10:00 AM',1,SYSDATE,'Ear pain','Booked');
INSERT INTO APPOINTMENT VALUES ('A003','P003','D003',TRUNC(SYSDATE),'10:12 AM',2,SYSDATE,'Leg pain','Booked');

INSERT INTO CONSULTATION VALUES ('C001','A001',TRUNC(SYSDATE),'Fever and headache','Viral fever','Paracetamol 500mg',TRUNC(SYSDATE)+5,'Completed','Drink water and rest',1);

INSERT INTO BILLING VALUES ('B001','A001',SYSDATE,500,150,0,50,600,'Paid','Cash',SYSDATE);

COMMIT;
