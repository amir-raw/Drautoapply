from fastapi import APIRouter
from backend.app.schemas import LLMSettingsRequest, LLMHealthResponse
from backend.app.services.llm_client import LLMClient
from backend.app import config

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/llm/health", response_model=LLMHealthResponse)
def check_llm_health():
    client = LLMClient(base_url=config.OLLAMA_URL, model=config.DEFAULT_MODEL)
    return client.check_health()


@router.post("/llm/configure")
def configure_llm(req: LLMSettingsRequest):
    if req.ollama_url:
        config.OLLAMA_URL = req.ollama_url
    if req.default_model:
        config.DEFAULT_MODEL = req.default_model

    client = LLMClient(base_url=config.OLLAMA_URL, model=config.DEFAULT_MODEL)
    health = client.check_health()
    return {
        "message": "LLM Settings updated successfully",
        "health": health
    }
