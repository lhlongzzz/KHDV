"""
ORM Models cho hệ thống UETransport (Khách hàng & Tài xế).
"""
from __future__ import annotations

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String
from sqlalchemy.sql import func

from database.db import Base


class CustomerDB(Base):
    __tablename__ = "customers"

    customer_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    phone = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, unique=True, nullable=True)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class DriverDB(Base):
    __tablename__ = "drivers"

    driver_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    phone = Column(String, unique=True, nullable=False, index=True)
    vehicle_type = Column(String, nullable=False, default="grab_car")
    vehicle_plate = Column(String, nullable=False)
    vehicle_model = Column(String, nullable=False)
    password_hash = Column(String, nullable=False)
    rating = Column(Float, default=5.0)
    total_trips = Column(Integer, default=0)
    total_income = Column(Integer, default=0)
    is_online = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
