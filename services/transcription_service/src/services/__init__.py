from .gemini_wrapper import GeminiWrapper

# expose a singleton so routes & workers share the same object
gemini_service = GeminiWrapper()

