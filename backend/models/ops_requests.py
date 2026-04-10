from pydantic import BaseModel, Field
from typing import Optional


class CreateBusRequest(BaseModel):
    bus_number: str = Field(..., min_length=1)
    bus_type: Optional[str] = None
    operator: Optional[str] = None
    night_halt: Optional[str] = None
    charging_station: Optional[str] = None
    parking_station: Optional[str] = None
    status: str = "Ops"
    night_soc: Optional[float] = None
    charging_location: Optional[str] = None
    charging_time_mins: Optional[int] = None


class UpdateBusRequest(CreateBusRequest):
    notes: Optional[str] = None


class CreateDriverRequest(BaseModel):
    name: str = Field(..., min_length=1)
    mobile: Optional[str] = None


class UpdateDriverRequest(CreateDriverRequest):
    pass


class CreateRosterRequest(BaseModel):
    roster_number: str = Field(..., min_length=1)
    plan_type: Optional[str] = None
    bus_id: Optional[int] = None
    driver_id: Optional[int] = None
    ops_days: Optional[int] = None
    plan_date: Optional[str] = None
    day_category: Optional[str] = None
    shift: Optional[str] = None
    status: str = "active"
    roster_type: str = "weekday"
    label: Optional[str] = None
    night_halt: Optional[str] = None
    charging_location: Optional[str] = None
    charging_time_mins: Optional[int] = None
    charging_window: Optional[str] = None
    effective_from: Optional[str] = None
    effective_until: Optional[str] = None
    primary_route: Optional[str] = None
    notes: Optional[str] = None
    trips: list = []


class UpdateRosterRequest(CreateRosterRequest):
    trips: list = []


class CreateTripRequest(BaseModel):
    trip_number: Optional[str] = None
    route_name: Optional[str] = None
    plan_type: Optional[str] = None
    start_point: Optional[str] = None
    end_point: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    travel_time_mins: Optional[int] = None
    km_running: Optional[float] = None
    dead_km: Optional[float] = None
    total_km: Optional[float] = None
    halt_time_mins: Optional[int] = None
    total_halt_mins: Optional[int] = None
    next_available: Optional[str] = None
    sequence: Optional[int] = None


class UpdateAssignmentRequest(BaseModel):
    bus_id: Optional[int] = None
    driver_id: Optional[int] = None
    notes: Optional[str] = None


class AttendanceRecord(BaseModel):
    driver_id: int
    date: str
    shift: Optional[str] = "First"
    status: str = "Present"
    steering_duty: Optional[str] = None
    driver_seq: Optional[str] = None
    roster_id: Optional[int] = None


class BulkAttendanceRequest(BaseModel):
    records: list[AttendanceRecord]


class UpdateAttendanceRequest(BaseModel):
    shift: Optional[str] = None
    status: Optional[str] = None
    steering_duty: Optional[str] = None
    driver_seq: Optional[str] = None
    roster_id: Optional[int] = None
