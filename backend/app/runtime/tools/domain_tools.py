import json
import uuid
from typing import List, Optional

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db.models import Appointment, SupportTicket
from app.db.session import AsyncSessionLocal

STANDARD_SLOTS = ["09:00 AM", "10:00 AM", "11:00 AM", "02:00 PM", "03:00 PM", "04:00 PM"]


# ==============================================================================
# 1. Appointment Booking Tools
# ==============================================================================
class CheckAvailabilityArgs(BaseModel):
    date_str: str = Field(..., description="Date in YYYY-MM-DD format")


class BookAppointmentArgs(BaseModel):
    customer_name: str = Field(..., min_length=1, description="Customer full name")
    date_str: str = Field(..., description="Date in YYYY-MM-DD format")
    time_slot: str = Field(..., description="Time slot e.g. '10:00 AM'")
    customer_email: Optional[str] = Field(default=None, description="Optional customer email")
    topic: Optional[str] = Field(default="Consultation", description="Meeting topic")


class CancelAppointmentArgs(BaseModel):
    appointment_id: str = Field(..., description="Appointment UUID")


async def check_availability_impl(date_str: str) -> dict:
    async with AsyncSessionLocal() as db:
        booked = (
            await db.execute(
                select(Appointment.time_slot).where(
                    Appointment.date_str == date_str.strip(),
                    Appointment.status == "confirmed",
                )
            )
        ).scalars().all()
    booked_set = set(booked)
    available = [s for s in STANDARD_SLOTS if s not in booked_set]
    return {"date": date_str, "available_slots": available, "booked_slots": list(booked_set)}


async def book_appointment_impl(
    customer_name: str,
    date_str: str,
    time_slot: str,
    customer_email: Optional[str] = None,
    topic: Optional[str] = "Consultation",
    agent_id: Optional[str] = None,
) -> dict:
    async with AsyncSessionLocal() as db:
        conflict = await db.scalar(
            select(Appointment).where(
                Appointment.date_str == date_str.strip(),
                Appointment.time_slot == time_slot.strip(),
                Appointment.status == "confirmed",
            )
        )
        if conflict:
            return {
                "status": "slot_unavailable",
                "message": f"Slot {time_slot} on {date_str} is already booked. Please choose another slot.",
            }
        appt = Appointment(
            agent_id=agent_id,
            customer_name=customer_name,
            customer_email=customer_email,
            date_str=date_str.strip(),
            time_slot=time_slot.strip(),
            topic=topic,
            status="confirmed",
        )
        db.add(appt)
        await db.commit()
        return {
            "status": "confirmed",
            "appointment_id": appt.id,
            "customer_name": appt.customer_name,
            "date": appt.date_str,
            "time_slot": appt.time_slot,
            "topic": appt.topic,
        }


async def list_appointments_impl() -> list:
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(select(Appointment).order_by(Appointment.created_at.desc()).limit(20))
        ).scalars().all()
        return [
            {
                "id": r.id,
                "customer_name": r.customer_name,
                "date": r.date_str,
                "time_slot": r.time_slot,
                "topic": r.topic,
                "status": r.status,
            }
            for r in rows
        ]


async def cancel_appointment_impl(appointment_id: str) -> dict:
    async with AsyncSessionLocal() as db:
        appt = await db.scalar(select(Appointment).where(Appointment.id == appointment_id))
        if not appt:
            return {"status": "not_found", "appointment_id": appointment_id}
        appt.status = "cancelled"
        await db.commit()
        return {"status": "cancelled", "appointment_id": appt.id}


def build_appointment_tools(agent_id: Optional[str] = None) -> List[StructuredTool]:
    async def _check(date_str: str) -> str:
        return json.dumps(await check_availability_impl(date_str))

    async def _book(
        customer_name: str,
        date_str: str,
        time_slot: str,
        customer_email: Optional[str] = None,
        topic: Optional[str] = "Consultation",
    ) -> str:
        return json.dumps(
            await book_appointment_impl(customer_name, date_str, time_slot, customer_email, topic, agent_id)
        )

    async def _list() -> str:
        return json.dumps(await list_appointments_impl())

    async def _cancel(appointment_id: str) -> str:
        return json.dumps(await cancel_appointment_impl(appointment_id))

    return [
        StructuredTool.from_function(coroutine=_check, name="check_availability", description="Check open appointment time slots for a given date (YYYY-MM-DD).", args_schema=CheckAvailabilityArgs),
        StructuredTool.from_function(coroutine=_book, name="book_appointment", description="Book an appointment slot for a customer.", args_schema=BookAppointmentArgs),
        StructuredTool.from_function(coroutine=_list, name="list_appointments", description="List recent confirmed and cancelled appointments."),
        StructuredTool.from_function(coroutine=_cancel, name="cancel_appointment", description="Cancel an appointment by appointment_id.", args_schema=CancelAppointmentArgs),
    ]


# ==============================================================================
# 2. Ticket Resolution Tools
# ==============================================================================
class CreateTicketArgs(BaseModel):
    title: str = Field(..., min_length=3, description="Short ticket title")
    description: str = Field(..., min_length=3, description="Detailed issue description")
    customer_name: Optional[str] = Field(default="Customer", description="Customer name")
    priority: str = Field(default="medium", pattern="^(low|medium|high)$", description="low, medium, or high")


class TicketLookupArgs(BaseModel):
    ticket_code: str = Field(..., description="Ticket code e.g. TKT-1A2B3C")


class UpdateTicketArgs(BaseModel):
    ticket_code: str = Field(..., description="Ticket code e.g. TKT-1A2B3C")
    status: str = Field(..., pattern="^(open|in_progress|resolved)$", description="open, in_progress, or resolved")
    resolution_note: Optional[str] = Field(default=None, description="Resolution summary or note")


async def create_ticket_impl(
    title: str,
    description: str,
    customer_name: Optional[str] = "Customer",
    priority: str = "medium",
    agent_id: Optional[str] = None,
) -> dict:
    code = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    async with AsyncSessionLocal() as db:
        t = SupportTicket(
            ticket_code=code,
            agent_id=agent_id,
            customer_name=customer_name,
            title=title,
            description=description,
            priority=priority,
            status="open",
        )
        db.add(t)
        await db.commit()
        return {"ticket_code": t.ticket_code, "status": t.status, "priority": t.priority, "title": t.title}


async def get_ticket_status_impl(ticket_code: str) -> dict:
    async with AsyncSessionLocal() as db:
        t = await db.scalar(select(SupportTicket).where(SupportTicket.ticket_code == ticket_code.strip().upper()))
        if not t:
            return {"found": False, "ticket_code": ticket_code}
        return {
            "found": True,
            "ticket_code": t.ticket_code,
            "title": t.title,
            "status": t.status,
            "priority": t.priority,
            "resolution_note": t.resolution_note,
        }


async def update_ticket_impl(ticket_code: str, status: str, resolution_note: Optional[str] = None) -> dict:
    async with AsyncSessionLocal() as db:
        t = await db.scalar(select(SupportTicket).where(SupportTicket.ticket_code == ticket_code.strip().upper()))
        if not t:
            return {"found": False, "ticket_code": ticket_code}
        t.status = status
        if resolution_note:
            t.resolution_note = resolution_note
        await db.commit()
        return {"ticket_code": t.ticket_code, "status": t.status, "resolution_note": t.resolution_note}


async def list_tickets_impl() -> list:
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(select(SupportTicket).order_by(SupportTicket.created_at.desc()).limit(20))
        ).scalars().all()
        return [
            {
                "ticket_code": r.ticket_code,
                "title": r.title,
                "priority": r.priority,
                "status": r.status,
                "resolution_note": r.resolution_note,
            }
            for r in rows
        ]


def build_ticket_tools(agent_id: Optional[str] = None) -> List[StructuredTool]:
    async def _create(
        title: str,
        description: str,
        customer_name: Optional[str] = "Customer",
        priority: str = "medium",
    ) -> str:
        return json.dumps(await create_ticket_impl(title, description, customer_name, priority, agent_id))

    async def _get(ticket_code: str) -> str:
        return json.dumps(await get_ticket_status_impl(ticket_code))

    async def _update(ticket_code: str, status: str, resolution_note: Optional[str] = None) -> str:
        return json.dumps(await update_ticket_impl(ticket_code, status, resolution_note))

    async def _list() -> str:
        return json.dumps(await list_tickets_impl())

    return [
        StructuredTool.from_function(coroutine=_create, name="create_support_ticket", description="Create a new support ticket and return its ticket_code.", args_schema=CreateTicketArgs),
        StructuredTool.from_function(coroutine=_get, name="get_ticket_status", description="Look up a support ticket status by ticket_code.", args_schema=TicketLookupArgs),
        StructuredTool.from_function(coroutine=_update, name="update_support_ticket", description="Update or resolve a support ticket with a resolution_note.", args_schema=UpdateTicketArgs),
        StructuredTool.from_function(coroutine=_list, name="list_support_tickets", description="List recent support tickets."),
    ]
