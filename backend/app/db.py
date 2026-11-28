from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from .models import Base, DeviceType, Group, Map, Node, NodeGroup, User, new_id
from .security import hash_password

DB_PATH = Path(os.getenv("DB_PATH", "data/app.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    
    # Add custom Node columns to existing SQLite databases.
    # create_all() creates tables but does not alter existing tables.
    node_columns = {
        "wan_ip": "VARCHAR",
        "mac_address": "VARCHAR",
        "management_port": "INTEGER",
        "management_url": "VARCHAR",
        "ssid": "VARCHAR",
        "connection_type": "VARCHAR",
        "location": "VARCHAR",
        "device_username": "VARCHAR",
        "device_password": "VARCHAR",
        "notes": "VARCHAR",
        "tailscale_ip": "VARCHAR",
        "tailscale_dns": "VARCHAR",
        "rdp_enabled": "BOOLEAN DEFAULT 0",
        "rdp_port": "INTEGER DEFAULT 3389",
        "rdp_username": "VARCHAR",
        "speed_download_mbps": "FLOAT",
        "speed_upload_mbps": "FLOAT",
        "speed_ping_ms": "FLOAT",
        "speed_jitter_ms": "FLOAT",
        "speed_last_checked_at": "DATETIME",
    }

    inspector = inspect(engine)
    existing_columns = {
        column["name"] for column in inspector.get_columns("nodes")
    }

    with engine.begin() as connection:
        for column_name, column_type in node_columns.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(
                        f'ALTER TABLE nodes ADD COLUMN '
                        f'"{column_name}" {column_type}'
                    )
                )
    with SessionLocal() as db:
        default_type = db.get(DeviceType, "device")
        if not default_type:
            db.add(DeviceType(id="device", name="Device", icon="📦"))
        elif default_type.name == "device":
            default_type.name = "Device"
            db.add(default_type)

        default_group = db.get(Group, "group_default")
        if not default_group:
            db.add(Group(id="group_default", name="Default", description="Default visibility group"))
        db.commit()

        if not db.query(User).first():
            username = os.getenv("DEFAULT_ADMIN_USERNAME", "admin")
            password = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123")
            db.add(User(
                id=new_id("user"),
                username=username,
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
            ))
            db.commit()

        # Compatibility helpers for older local databases.
        for user in db.query(User).all():
            if user.role == "support":
                user.role = "member"
                db.add(user)
        db.commit()

        known_type_ids = {item.id for item in db.query(DeviceType).all()}
        for node in db.query(Node).all():
            if node.type not in known_type_ids:
                node.type = "device"
                db.add(node)
            has_group = db.query(NodeGroup).filter(NodeGroup.node_id == node.id).first()
            if not has_group:
                db.add(NodeGroup(node_id=node.id, group_id="group_default"))
        db.commit()

        root = db.get(Map, "root")
        if root:
            return

        db.add(Map(id="root", name="Company Network"))
        db.commit()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
