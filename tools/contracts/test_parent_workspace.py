"""Exercise the actual guardian SQL against a disposable PostgreSQL database."""
import os
import re
from pathlib import Path
import uuid
import unittest
import psycopg
from psycopg.rows import dict_row

ROOT=Path(__file__).resolve().parents[2]
SOURCE=(ROOT/"src/SmartSchool.Api/Features/ParentWorkspace.cs").read_text()
def query(name):
    body=re.search(r'const string '+name+r' = """(.*?)""";',SOURCE,re.S).group(1)
    return re.sub(r"@(\w+)",r"%(\1)s",body)

class ParentQueryContract(unittest.TestCase):
    def test_guardian_scope_permissions_and_published_results(self):
        with psycopg.connect(os.environ["SMARTSCHOOL_TEST_DATABASE_URL"],row_factory=dict_row) as db:
            # CI's isolated database only. No destructive statements or production data.
            for statement in (
                "CREATE SCHEMA student","CREATE SCHEMA finance","CREATE SCHEMA exam",
                "CREATE TABLE student.guardian(guardian_id uuid,tenant_id uuid,user_id uuid,full_name text,is_active bool)",
                "CREATE TABLE student.student(student_id uuid,tenant_id uuid,student_number text,first_name text,last_name text,is_active bool)",
                "CREATE TABLE student.student_guardian(tenant_id uuid,guardian_id uuid,student_id uuid,is_active bool,can_view_academics bool,can_view_finance bool)",
                "CREATE TABLE student.attendance(tenant_id uuid,student_id uuid,is_active bool,attendance_date date,attendance_status text)",
                "CREATE TABLE finance.student_invoice(tenant_id uuid,student_id uuid,is_active bool,status text,balance_amount numeric)",
                "CREATE TABLE exam.exam(tenant_id uuid,exam_id uuid,is_active bool,status text,name text)",
                "CREATE TABLE exam.exam_subject(tenant_id uuid,exam_subject_id uuid,exam_id uuid,is_active bool,name text,exam_date date)",
                "CREATE TABLE exam.student_exam_result(tenant_id uuid,student_exam_result_id uuid,student_id uuid,exam_subject_id uuid,is_active bool,percentage numeric,grade text,is_absent bool)",
            ):db.execute(statement)
            t,other,u,g,s,private,g2,u2,published,draft,ps,ds=(uuid.uuid4() for _ in range(12))
            db.execute("INSERT INTO student.guardian VALUES (%s,%s,%s,'Guardian',true),(%s,%s,%s,'Other',true)",(g,t,u,g2,t,u2))
            db.execute("INSERT INTO student.student VALUES (%s,%s,'S1','Child','One',true),(%s,%s,'S2','Private','Child',true)",(s,t,private,t))
            db.execute("INSERT INTO student.student_guardian VALUES (%s,%s,%s,true,true,false),(%s,%s,%s,true,false,true)",(t,g,s,t,g2,private))
            db.execute("INSERT INTO student.attendance VALUES (%s,%s,true,CURRENT_DATE,'PRESENT'),(%s,%s,true,CURRENT_DATE,'ABSENT'),(%s,%s,true,CURRENT_DATE,'ABSENT')",(t,s,other,s,t,private))
            db.execute("INSERT INTO finance.student_invoice VALUES (%s,%s,true,'UNPAID',500),(%s,%s,true,'UNPAID',200)",(t,s,t,private))
            db.execute("INSERT INTO exam.exam VALUES (%s,%s,true,'PUBLISHED','Published'),(%s,%s,true,'DRAFT','Draft')",(t,published,t,draft))
            db.execute("INSERT INTO exam.exam_subject VALUES (%s,%s,%s,true,'Mathematics',CURRENT_DATE),(%s,%s,%s,true,'Draft course',CURRENT_DATE)",(t,ps,published,t,ds,draft))
            for student,subject in ((s,ps),(s,ds),(private,ps)):
                db.execute("INSERT INTO exam.student_exam_result VALUES (%s,%s,%s,%s,true,90,'A',false)",(t,uuid.uuid4(),student,subject))
            args={"TenantId":t,"UserId":u,"GuardianId":g}
            self.assertEqual(db.execute(query("guardianSql"),args).fetchone()["GuardianId"],g)
            children=db.execute(query("childrenSql"),args).fetchall()
            self.assertEqual(len(children),1)
            self.assertEqual(children[0]["StudentId"],s)
            self.assertEqual(children[0]["PresentMarks"],1)
            self.assertEqual(children[0]["AbsentMarks"],0)
            self.assertIsNone(children[0]["OutstandingBalance"])
            results=db.execute(query("resultsSql"),args).fetchall()
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["ExamName"],"Published")
            self.assertEqual(db.execute(query("childrenSql"),{**args,"GuardianId":g2}).fetchall(),[])
            self.assertEqual(db.execute(query("resultsSql"),{**args,"GuardianId":g2}).fetchall(),[])
            no_academics={**args,"UserId":u2,"GuardianId":g2}
            self.assertIsNone(db.execute(query("childrenSql"),no_academics).fetchone()["AttendanceMarks"])
            self.assertEqual(db.execute(query("resultsSql"),no_academics).fetchall(),[])
            # Roll back all synthetic schema and rows.
            db.rollback()

if __name__=="__main__":
    unittest.main()
