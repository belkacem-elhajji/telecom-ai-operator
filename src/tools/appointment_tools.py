"""
src/tools/appointment_tools.py
-------------------------------
"""
from __future__ import annotations

from src.db.repositories import AppointmentRepository
from src.schemas.tools import (
    AppointmentRow,
    CheckAppointmentInput,
    CheckAppointmentOutput,
    CreateAppointmentInput,
    CreateAppointmentOutput,
)


def create_appointment(payload: CreateAppointmentInput) -> CreateAppointmentOutput:
    row = AppointmentRepository.create(
        customer_id=payload.customer_id,
        slot=payload.slot_datetime,
        purpose=payload.purpose,
    )
    return CreateAppointmentOutput(**row)


def check_appointment(payload: CheckAppointmentInput) -> CheckAppointmentOutput:
    rows = AppointmentRepository.find_for_customer(payload.customer_id)
    return CheckAppointmentOutput(
        customer_id=payload.customer_id,
        appointments=[AppointmentRow(**r) for r in rows],
    )
