from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


# Application Schemas
class ApplicationBase(BaseModel):
    job_title: str
    institution_or_company: str
    job_type: str = Field(default="industry", pattern="^(academic|industry)$")
    portal_url: Optional[str] = None
    status: str = Field(default="saved", pattern="^(saved|applied|interviewing|rejected|accepted)$")
    notes: Optional[str] = None


class ApplicationCreate(ApplicationBase):
    pass


class ApplicationUpdate(BaseModel):
    job_title: Optional[str] = None
    institution_or_company: Optional[str] = None
    job_type: Optional[str] = None
    portal_url: Optional[str] = None
    status: Optional[str] = None
    applied_date: Optional[datetime] = None
    notes: Optional[str] = None


class ApplicationResponse(ApplicationBase):
    id: int
    applied_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Document Schemas
class DocumentBase(BaseModel):
    type: str = Field(..., pattern="^(cv|cover_letter|research_statement|teaching_statement|portfolio)$")
    version_name: str


class DocumentResponse(DocumentBase):
    id: int
    file_path: str
    extracted_text: Optional[str] = None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Field Mapping / Profile Schemas
class FieldMappingBase(BaseModel):
    field_category: str
    field_key: str
    field_value: str


class FieldMappingCreate(FieldMappingBase):
    pass


class FieldMappingResponse(FieldMappingBase):
    id: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserProfileUpdate(BaseModel):
    mappings: List[FieldMappingCreate]


# Automation Schemas
class AutomationTriggerRequest(BaseModel):
    portal_url: str
    job_type: Optional[str] = None  # Auto-detected if None
    application_id: Optional[int] = None
    auto_submit: bool = False


class AutomationStatusResponse(BaseModel):
    status: str
    message: str
    application_id: Optional[int] = None
    detected_portal_type: Optional[str] = None
    filled_fields_count: int = 0
    logs: List[Dict[str, Any]] = []


# Credential Schemas
class CredentialBase(BaseModel):
    platform_name: str
    username: str
    password: str


class CredentialCreate(CredentialBase):
    pass


class CredentialResponse(BaseModel):
    id: int
    platform_name: str
    username: str
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Crawler Schemas
class CrawlRequest(BaseModel):
    query: str
    location: Optional[str] = "Remote"
    platform: str = Field(default="all", pattern="^(all|linkedin|workday|indeed)$")
    max_results: int = Field(default=5, ge=1, le=20)
    auto_apply: bool = False  # If True, automatically auto-fill & submit each crawled job!


class CrawledJobItem(BaseModel):
    title: str
    company: str
    url: str
    location: Optional[str] = None
    job_type: str = "industry"
    application_id: Optional[int] = None
    apply_status: Optional[str] = "saved"


class CrawlResponse(BaseModel):
    status: str
    total_crawled: int
    jobs: List[CrawledJobItem]
    logs: List[Dict[str, Any]] = []


# LLM Settings Schemas
class LLMSettingsRequest(BaseModel):
    ollama_url: Optional[str] = None
    default_model: Optional[str] = None


class LLMHealthResponse(BaseModel):
    online: bool
    url: str
    available_models: List[str] = []
    current_model: str
