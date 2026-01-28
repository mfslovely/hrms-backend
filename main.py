from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, datetime
from typing import List, Optional
import models
import schemas
from database import engine, get_db
from sqlalchemy.orm import joinedload


# Create database tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="HRMS Lite API",
    description="A lightweight Human Resource Management System",
    version="1.0.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root endpoint
@app.get("/")
def read_root():
    return {
        "message": "Welcome to HRMS Lite API",
        "version": "1.0.0",
        "endpoints": {
            "employees": "/api/employees",
            "attendance": "/api/attendance",
            "dashboard": "/api/dashboard"
        }
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/api/employees", response_model=schemas.Employee, status_code=status.HTTP_201_CREATED)
def create_employee(employee: schemas.EmployeeCreate, db: Session = Depends(get_db)):
    """Create a new employee"""
    
    # Check if employee_id already exists
    existing_employee = db.query(models.Employee).filter(
        models.Employee.employee_id == employee.employee_id
    ).first()
    
    if existing_employee:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Employee ID '{employee.employee_id}' already exists"
        )
    
    # Check if email already exists
    existing_email = db.query(models.Employee).filter(
        models.Employee.email == employee.email
    ).first()
    
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Email '{employee.email}' is already registered"
        )
    
    # Create new employee
    db_employee = models.Employee(**employee.model_dump())
    db.add(db_employee)
    db.commit()
    db.refresh(db_employee)
    
    return db_employee

@app.get("/api/employees", response_model=List[schemas.EmployeeWithStats])
def get_all_employees(db: Session = Depends(get_db)):
    """Get all employees with attendance statistics"""
    
    employees = db.query(models.Employee).all()
    
    result = []
    for emp in employees:
        # Calculate attendance stats
        present_count = db.query(models.Attendance).filter(
            models.Attendance.employee_id == emp.id,
            models.Attendance.status == "Present"
        ).count()
        
        absent_count = db.query(models.Attendance).filter(
            models.Attendance.employee_id == emp.id,
            models.Attendance.status == "Absent"
        ).count()
        
        emp_dict = {
            "id": emp.id,
            "employee_id": emp.employee_id,
            "full_name": emp.full_name,
            "email": emp.email,
            "department": emp.department,
            "total_present_days": present_count,
            "total_absent_days": absent_count
        }
        result.append(emp_dict)
    
    return result

@app.get("/api/employees/{employee_id}", response_model=schemas.EmployeeWithStats)
def get_employee(employee_id: int, db: Session = Depends(get_db)):
    """Get a specific employee by ID"""
    
    employee = db.query(models.Employee).filter(models.Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with ID {employee_id} not found"
        )
    
    # Calculate attendance stats
    present_count = db.query(models.Attendance).filter(
        models.Attendance.employee_id == employee.id,
        models.Attendance.status == "Present"
    ).count()
    
    absent_count = db.query(models.Attendance).filter(
        models.Attendance.employee_id == employee.id,
        models.Attendance.status == "Absent"
    ).count()
    
    return {
        "id": employee.id,
        "employee_id": employee.employee_id,
        "full_name": employee.full_name,
        "email": employee.email,
        "department": employee.department,
        "total_present_days": present_count,
        "total_absent_days": absent_count
    }

@app.delete("/api/employees/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(employee_id: int, db: Session = Depends(get_db)):
    """Delete an employee (and all associated attendance records)"""
    
    employee = db.query(models.Employee).filter(models.Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with ID {employee_id} not found"
        )
    
    db.delete(employee)
    db.commit()
    
    return None

# ==================== ATTENDANCE ENDPOINTS ====================

@app.post("/api/attendance", response_model=schemas.Attendance, status_code=status.HTTP_201_CREATED)
def mark_attendance(attendance: schemas.AttendanceCreate, db: Session = Depends(get_db)):
    """Mark attendance for an employee"""
    
    # Check if employee exists
    employee = db.query(models.Employee).filter(
        models.Employee.id == attendance.employee_id
    ).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with ID {attendance.employee_id} not found"
        )
    
    # Check if attendance already exists for this date
    existing_attendance = db.query(models.Attendance).filter(
        models.Attendance.employee_id == attendance.employee_id,
        models.Attendance.date == attendance.date
    ).first()
    
    if existing_attendance:
        # Update existing attendance
        existing_attendance.status = attendance.status
        db.commit()
        db.refresh(existing_attendance)
        return existing_attendance
    
    # Create new attendance record
    db_attendance = models.Attendance(**attendance.model_dump())
    db.add(db_attendance)
    db.commit()
    db.refresh(db_attendance)
    
    return db_attendance

@app.get("/api/attendance", response_model=List[schemas.AttendanceWithEmployee])
def get_all_attendance(
    employee_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    db: Session = Depends(get_db)
):
    query = db.query(models.Attendance).options(
        joinedload(models.Attendance.employee)
    )

    if employee_id:
        query = query.filter(models.Attendance.employee_id == employee_id)

    if date_from:
        query = query.filter(models.Attendance.date >= date_from)

    if date_to:
        query = query.filter(models.Attendance.date <= date_to)

    attendance_records = query.order_by(models.Attendance.date.desc()).all()
    return attendance_records


@app.get("/api/attendance/employee/{employee_id}", response_model=schemas.AttendanceSummary)
def get_employee_attendance(employee_id: int, db: Session = Depends(get_db)):
    """Get attendance summary for a specific employee"""
    
    # Check if employee exists
    employee = db.query(models.Employee).filter(models.Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with ID {employee_id} not found"
        )
    
    # Get attendance records
    attendance_records = db.query(models.Attendance).filter(
        models.Attendance.employee_id == employee_id
    ).order_by(models.Attendance.date.desc()).all()
    
    # Calculate statistics
    total_present = sum(1 for record in attendance_records if record.status == "Present")
    total_absent = sum(1 for record in attendance_records if record.status == "Absent")
    
    return {
        "employee_id": employee.id,
        "employee_name": employee.full_name,
        "total_present": total_present,
        "total_absent": total_absent,
        "attendance_records": attendance_records
    }

@app.delete("/api/attendance/{attendance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attendance(attendance_id: int, db: Session = Depends(get_db)):
    """Delete an attendance record"""
    
    attendance = db.query(models.Attendance).filter(
        models.Attendance.id == attendance_id
    ).first()
    
    if not attendance:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Attendance record with ID {attendance_id} not found"
        )
    
    db.delete(attendance)
    db.commit()
    
    return None

# ==================== DASHBOARD ENDPOINT ====================

@app.get("/api/dashboard", response_model=schemas.DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Get dashboard statistics"""
    
    today = date.today()
    
    total_employees = db.query(models.Employee).count()
    total_attendance_records = db.query(models.Attendance).count()
    
    present_today = db.query(models.Attendance).filter(
        models.Attendance.date == today,
        models.Attendance.status == "Present"
    ).count()
    
    absent_today = db.query(models.Attendance).filter(
        models.Attendance.date == today,
        models.Attendance.status == "Absent"
    ).count()
    
    return {
        "total_employees": total_employees,
        "total_attendance_records": total_attendance_records,
        "present_today": present_today,
        "absent_today": absent_today
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)