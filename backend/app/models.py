from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.database import Base


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    job_title = Column(String(255), nullable=False)
    institution_or_company = Column(String(255), nullable=False)
    job_type = Column(String(50), nullable=False, default="industry")  # 'academic' | 'industry'
    portal_url = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="saved")  # 'saved', 'applied', 'interviewing', 'rejected', 'accepted'
    applied_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    logs = relationship("AutomationLog", back_populates="application", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String(50), nullable=False)  # 'cv', 'cover_letter', 'research_statement', 'teaching_statement', 'portfolio'
    file_path = Column(Text, nullable=False)
    version_name = Column(String(255), nullable=False)
    extracted_text = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class FieldMapping(Base):
    __tablename__ = "field_mappings"

    id = Column(Integer, primary_key=True, index=True)
    field_category = Column(String(50), nullable=False)  # 'personal', 'education', 'experience', 'references', 'eeo', 'custom'
    field_key = Column(String(100), unique=True, nullable=False)
    field_value = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AutomationLog(Base):
    __tablename__ = "automation_logs"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=True)
    step_name = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)  # 'pending', 'in_progress', 'completed', 'paused_for_review', 'failed'
    log_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    application = relationship("Application", back_populates="logs")


class PlatformCredential(Base):
    __tablename__ = "platform_credentials"

    id = Column(Integer, primary_key=True, index=True)
    platform_name = Column(String(50), nullable=False)  # 'linkedin', 'workday', 'indeed', 'custom'
    username = Column(String(255), nullable=False)
    password = Column(String(255), nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
