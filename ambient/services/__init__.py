from .system import SystemMonitor
from .weather import WeatherService
from .clipboard import ClipboardService
from .ai_engine import (
    ollama_available, ollama_chat, list_models, local_summarize, local_rewrite,
    local_grammar_issues, local_explain_code, ACTIONS,
)
