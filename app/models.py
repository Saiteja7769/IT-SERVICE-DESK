"""Pydantic schemas for the IT Service Desk & Incident Analytics API."""
from typing import Optional
from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5, max_length=4000)
    category: str = Field(
        ...,
        pattern="^(Network|Hardware|Software|Access & IAM|Security|Cloud & Infra)$",
    )
    priority: str = Field(
        default="P3 - Medium",
        pattern="^(P1 - Critical|P2 - High|P3 - Medium|P4 - Low)$",
    )
    impact: str = Field(
        default="Department",
        pattern="^(Enterprise|Department|Individual)$",
    )
    department: str = Field(..., min_length=2, max_length=100)
    reporter_name: str = Field(..., min_length=2, max_length=120)
    reporter_email: str = Field(..., min_length=5, max_length=160)


class IncidentUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None,
        pattern="^(Open|In Progress|Pending|Resolved|Closed)$",
    )
    priority: Optional[str] = Field(
        default=None,
        pattern="^(P1 - Critical|P2 - High|P3 - Medium|P4 - Low)$",
    )
    assigned_to: Optional[str] = Field(default=None, max_length=120)
    root_cause: Optional[str] = Field(default=None, max_length=1000)
    resolution_notes: Optional[str] = Field(default=None, max_length=2000)
    updated_by: str = Field(default="IT Support", max_length=120)


class CommentCreate(BaseModel):
    author: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="IT Support", pattern="^(Employee|IT Support|Manager)$")
    body: str = Field(..., min_length=1, max_length=2000)
