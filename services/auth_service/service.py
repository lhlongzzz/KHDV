"""
Dịch vụ Xác thực & Quản lý Tài khoản (Auth Service) theo kiến trúc SOA.
- Hash & verify mật khẩu bằng bcrypt (passlib)
- Tạo & xác minh JWT token (python-jose)
- Lưu trữ tài khoản Khách hàng & Tài xế vào SQLite qua SQLAlchemy
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from database.models import CustomerDB, DriverDB
from services.auth_service.contracts import AuthResultDTO, UserRole
from services.base import ServiceResult

SECRET_KEY = os.getenv("JWT_SECRET", "uetransport-dev-secret-key-change-in-prod")
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _customer_to_dict(c: CustomerDB) -> Dict[str, Any]:
    return {
        "customer_id": c.customer_id,
        "name": c.name,
        "phone": c.phone,
        "email": c.email,
    }


def _driver_to_dict(d: DriverDB) -> Dict[str, Any]:
    return {
        "driver_id": d.driver_id,
        "name": d.name,
        "phone": d.phone,
        "vehicle_type": d.vehicle_type,
        "vehicle_plate": d.vehicle_plate,
        "vehicle_model": d.vehicle_model,
        "rating": d.rating,
        "total_trips": d.total_trips,
        "total_income": d.total_income,
        "is_online": d.is_online,
    }


class AuthService:
    """Quản lý đăng ký, đăng nhập và xác thực JWT cho Khách hàng & Tài xế."""

    def hash_password(self, password: str) -> str:
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, password_hash: str) -> bool:
        return pwd_context.verify(plain_password, password_hash)

    def create_token(self, user_id: str, role: str) -> str:
        expire = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_HOURS)
        payload = {"sub": user_id, "role": role, "exp": expire}
        return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    def decode_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Giải mã JWT token; trả về payload dict hoặc None nếu không hợp lệ."""
        try:
            return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            return None

    def register_customer(
        self,
        db: Session,
        name: str,
        phone: str,
        password: str,
        email: Optional[str] = None,
    ) -> ServiceResult[AuthResultDTO]:
        name = name.strip()
        phone = phone.strip()
        email_clean = email.strip() if email and email.strip() else None

        if not name or not phone or not password:
            return ServiceResult.fail("Vui lòng nhập đầy đủ họ tên, số điện thoại và mật khẩu")
        if len(password) < 4:
            return ServiceResult.fail("Mật khẩu phải có ít nhất 4 ký tự")

        if db.query(CustomerDB).filter(CustomerDB.phone == phone).first():
            return ServiceResult.fail("Số điện thoại này đã được đăng ký tài khoản khách hàng")
        if email_clean and db.query(CustomerDB).filter(CustomerDB.email == email_clean).first():
            return ServiceResult.fail("Email này đã được sử dụng")

        cid = f"CUST_{uuid.uuid4().hex[:8].upper()}"
        cust = CustomerDB(
            customer_id=cid,
            name=name,
            phone=phone,
            email=email_clean,
            password_hash=self.hash_password(password),
        )
        db.add(cust)
        db.commit()
        db.refresh(cust)

        token = self.create_token(cust.customer_id, UserRole.CUSTOMER.value)
        return ServiceResult.ok(
            AuthResultDTO(
                access_token=token,
                token_type="bearer",
                user_id=cust.customer_id,
                role=UserRole.CUSTOMER.value,
                name=cust.name,
                phone=cust.phone,
                profile=_customer_to_dict(cust),
            )
        )

    def register_driver(
        self,
        db: Session,
        name: str,
        phone: str,
        password: str,
        vehicle_type: str = "grab_car",
        vehicle_plate: str = "",
        vehicle_model: str = "",
    ) -> ServiceResult[AuthResultDTO]:
        name = name.strip()
        phone = phone.strip()
        vehicle_plate = vehicle_plate.strip()
        vehicle_model = vehicle_model.strip()

        if not name or not phone or not password or not vehicle_plate or not vehicle_model:
            return ServiceResult.fail("Vui lòng nhập đầy đủ thông tin tài xế, biển số, mẫu xe và mật khẩu")
        if len(password) < 4:
            return ServiceResult.fail("Mật khẩu phải có ít nhất 4 ký tự")

        if db.query(DriverDB).filter(DriverDB.phone == phone).first():
            return ServiceResult.fail("Số điện thoại này đã được đăng ký tài khoản tài xế")

        did = f"DRV_{uuid.uuid4().hex[:8].upper()}"
        drv = DriverDB(
            driver_id=did,
            name=name,
            phone=phone,
            vehicle_type=vehicle_type,
            vehicle_plate=vehicle_plate,
            vehicle_model=vehicle_model,
            password_hash=self.hash_password(password),
        )
        db.add(drv)
        db.commit()
        db.refresh(drv)

        token = self.create_token(drv.driver_id, UserRole.DRIVER.value)
        return ServiceResult.ok(
            AuthResultDTO(
                access_token=token,
                token_type="bearer",
                user_id=drv.driver_id,
                role=UserRole.DRIVER.value,
                name=drv.name,
                phone=drv.phone,
                profile=_driver_to_dict(drv),
            )
        )

    def login(
        self,
        db: Session,
        phone: str,
        password: str,
        role: str = UserRole.CUSTOMER.value,
    ) -> ServiceResult[AuthResultDTO]:
        phone = phone.strip()
        if not phone or not password:
            return ServiceResult.fail("Vui lòng nhập số điện thoại và mật khẩu")

        if role == UserRole.CUSTOMER.value:
            user = db.query(CustomerDB).filter(CustomerDB.phone == phone).first()
            if not user or not self.verify_password(password, user.password_hash):
                return ServiceResult.fail("Số điện thoại hoặc mật khẩu không đúng")
            token = self.create_token(user.customer_id, UserRole.CUSTOMER.value)
            return ServiceResult.ok(
                AuthResultDTO(
                    access_token=token,
                    token_type="bearer",
                    user_id=user.customer_id,
                    role=UserRole.CUSTOMER.value,
                    name=user.name,
                    phone=user.phone,
                    profile=_customer_to_dict(user),
                )
            )

        if role == UserRole.DRIVER.value:
            user = db.query(DriverDB).filter(DriverDB.phone == phone).first()
            if not user or not self.verify_password(password, user.password_hash):
                return ServiceResult.fail("Số điện thoại hoặc mật khẩu không đúng")
            token = self.create_token(user.driver_id, UserRole.DRIVER.value)
            return ServiceResult.ok(
                AuthResultDTO(
                    access_token=token,
                    token_type="bearer",
                    user_id=user.driver_id,
                    role=UserRole.DRIVER.value,
                    name=user.name,
                    phone=user.phone,
                    profile=_driver_to_dict(user),
                )
            )

        return ServiceResult.fail(f"Vai trò không hợp lệ: {role}")

    def get_user_profile(
        self, db: Session, user_id: str, role: str
    ) -> ServiceResult[Dict[str, Any]]:
        if role == UserRole.CUSTOMER.value:
            cust = db.query(CustomerDB).filter(CustomerDB.customer_id == user_id).first()
            if not cust:
                return ServiceResult.fail("Không tìm thấy tài khoản khách hàng")
            return ServiceResult.ok({"role": role, "user": _customer_to_dict(cust)})
        if role == UserRole.DRIVER.value:
            drv = db.query(DriverDB).filter(DriverDB.driver_id == user_id).first()
            if not drv:
                return ServiceResult.fail("Không tìm thấy tài khoản tài xế")
            return ServiceResult.ok({"role": role, "user": _driver_to_dict(drv)})
        return ServiceResult.fail(f"Vai trò không hợp lệ: {role}")
