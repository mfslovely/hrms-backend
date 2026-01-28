from pydantic import BaseModel, EmailStr, Field, field_validator
from datetime import date
from typing import Optional, List

# Employee Schemas
class EmployeeBase(BaseModel):
    employee_id: str = Field(..., min_length=1, max_length=50)
    full_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    department: str = Field(..., min_length=1, max_length=100)

    @field_validator('employee_id', 'full_name', 'department')
    @classmethod
    def validate_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Field cannot be empty or whitespace only')
        return v.strip()

class EmployeeCreate(EmployeeBase):
    pass

class Employee(EmployeeBase):
    id: int

    class Config:
        from_attributes = True

# Attendance Schemas
class AttendanceBase(BaseModel):
    employee_id: int
    date: date
    status: str

    @field_validator('status')
    @classmethod
    def validate_status(cls, v):
        if v not in ['Present', 'Absent']:
            raise ValueError('Status must be either "Present" or "Absent"')
        return v

class AttendanceCreate(AttendanceBase):
    pass

class Attendance(AttendanceBase):
    id: int

    class Config:
        from_attributes = True

class AttendanceWithEmployee(Attendance):
    employee: Employee

# Response Schemas
class EmployeeWithStats(Employee):
    total_present_days: Optional[int] = 0
    total_absent_days: Optional[int] = 0

class AttendanceSummary(BaseModel):
    employee_id: int
    employee_name: str
    total_present: int
    total_absent: int
    attendance_records: List[Attendance]

# Dashboard Schema
class DashboardStats(BaseModel):
    total_employees: int
    total_attendance_records: int
    present_today: int
    absent_today: int