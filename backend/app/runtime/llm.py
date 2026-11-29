from abc import ABC, abstractmethod
from typing import Set, List
import numpy as np
import logging
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.embeddings import Embeddings
from app.core.config import settings

logger = logging.getLogger("agent_studio.llm")

def l2_normalize(vecs: np.ndarray | List[List[float]]) -> np.ndarray:
    v = np.asarray(vecs, dtype="float32")
    if v.ndim == 1:
        v = v.reshape(1, -1)
    norms = np.linalg.norm(v, axis=1, keepdims=True)
    norms[norms == 0] = 1e-12
    return v / norms

class LLMProvider(ABC):
    @abstractmethod
    def allowed_models(self) -> Set[str]:
        pass

    @abstractmethod
    def model_for(self, tier: str) -> str:
        pass

    @abstractmethod
    def get_chat_model(self, model: str, temperature: float = 0.2) -> BaseChatModel:
        pass

    @abstractmethod
    def get_embeddings(self, task: str = "RETRIEVAL_DOCUMENT") -> Embeddings:
        pass


class GeminiProvider(LLMProvider):
    def allowed_models(self) -> Set[str]:
        return {settings.GEMINI_FAST_MODEL, settings.GEMINI_PRO_MODEL}

    def model_for(self, tier: str) -> str:
        mapping = {
            "fast": settings.GEMINI_FAST_MODEL,
            "pro": settings.GEMINI_PRO_MODEL,
        }
        return mapping.get(tier, settings.GEMINI_FAST_MODEL)

    def get_chat_model(self, model: str, temperature: float = 0.2) -> BaseChatModel:
        from langchain_google_genai import ChatGoogleGenerativeAI
        if not settings.GEMINI_API_KEY:
            # Fallback for dev / unconfigured API keys
            logger.warning("GEMINI_API_KEY is not set. Chat calls will fail if invoked.")
        return ChatGoogleGenerativeAI(
            model=model,
            temperature=temperature,
            google_api_key=settings.GEMINI_API_KEY or "dummy_key",
            max_retries=4,
            timeout=60,
        )

    def get_embeddings(self, task: str = "RETRIEVAL_DOCUMENT") -> Embeddings:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        return GoogleGenerativeAIEmbeddings(
            model=settings.EMBED_MODEL,
            task_type=task,
            google_api_key=settings.GEMINI_API_KEY or "dummy_key",
        )


class AzureProvider(LLMProvider):
    def allowed_models(self) -> Set[str]:
        return {settings.AZURE_CHAT_DEPLOYMENT} if settings.AZURE_CHAT_DEPLOYMENT else {"gpt-4o"}

    def model_for(self, tier: str) -> str:
        return settings.AZURE_CHAT_DEPLOYMENT or "gpt-4o"

    def get_chat_model(self, model: str, temperature: float = 0.2) -> BaseChatModel:
        from langchain_openai import AzureChatOpenAI
        return AzureChatOpenAI(
            azure_deployment=model,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT or "https://dummy.openai.azure.com",
            api_key=settings.AZURE_OPENAI_API_KEY or "dummy_key",
            temperature=temperature,
            timeout=60,
        )

    def get_embeddings(self, task: str = "RETRIEVAL_DOCUMENT") -> Embeddings:
        from langchain_openai import AzureOpenAIEmbeddings
        return AzureOpenAIEmbeddings(
            azure_deployment=settings.EMBED_MODEL,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT or "https://dummy.openai.azure.com",
            api_key=settings.AZURE_OPENAI_API_KEY or "dummy_key",
        )


class ProviderRegistry:
    def __init__(self):
        self._providers = {
            "gemini": GeminiProvider(),
            "azure_openai": AzureProvider(),
        }

    def get(self, name: str) -> LLMProvider:
        if name not in self._providers:
            raise ValueError(f"Unknown LLM provider '{name}'")
        return self._providers[name]

provider_registry = ProviderRegistry()
