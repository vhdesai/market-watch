"""Unified MLX LLM wrapper for agent reasoning."""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class MLXLLM:
    """
    Wrapper around mlx-lm for agent reasoning.
    Handles model loading, generation, and tool-call formatting.
    """

    def __init__(self, model_name: str = "mlx-community/Phi-3.5-mini-instruct-4bit",
                 max_tokens: int = 512, temperature: float = 0.1):
        self.model_name = model_name
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._model = None
        self._tokenizer = None

    def _load(self):
        """Lazy-load the model."""
        if self._model is not None:
            return

        from mlx_lm import load
        logger.info(f"Loading {self.model_name}...")
        self._model, self._tokenizer = load(self.model_name)
        logger.info("Model loaded.")

    def generate(self, messages: list[dict], tools: list[dict] = None) -> str:
        """
        Generate a response given message history and available tools.
        Formats the conversation with tool descriptions and returns raw text.
        """
        self._load()
        from mlx_lm import generate as mlx_generate

        prompt = self._format_prompt(messages, tools)

        kwargs = {"max_tokens": self.max_tokens}

        # mlx-lm >= 0.20 removed the `temp` kwarg in favor of a sampler object.
        # Build a sampler when available and fall back to the legacy `temp` kwarg
        # so this runs across mlx-lm versions on the Mac Studio.
        sampler = self._make_sampler()
        if sampler is not None:
            kwargs["sampler"] = sampler
        else:
            kwargs["temp"] = self.temperature

        try:
            response = mlx_generate(self._model, self._tokenizer, prompt=prompt, **kwargs)
        except TypeError:
            # Signature mismatch across versions — retry with the other convention.
            kwargs.pop("sampler", None)
            kwargs.pop("temp", None)
            if sampler is None:
                new_sampler = self._make_sampler()
                if new_sampler is not None:
                    kwargs["sampler"] = new_sampler
            else:
                kwargs["temp"] = self.temperature
            response = mlx_generate(self._model, self._tokenizer, prompt=prompt, **kwargs)

        return response.strip()

    def _make_sampler(self):
        """Return an mlx-lm sampler for the configured temperature, or None on old versions."""
        for module in ("mlx_lm.sample_utils", "mlx_lm.utils"):
            try:
                mod = __import__(module, fromlist=["make_sampler"])
                make_sampler = getattr(mod, "make_sampler")
                return make_sampler(temp=self.temperature)
            except (ImportError, AttributeError):
                continue
        return None

    def _format_prompt(self, messages: list[dict], tools: list[dict] = None) -> str:
        """Format messages into the model's expected chat template."""
        parts = []

        # System message with tools
        system_msg = ""
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
                break

        if tools:
            tool_desc = "\n".join(
                f"- {t['name']}: {t['description']} | Args: {t['parameters']}"
                for t in tools
            )
            system_msg += f"\n\nAvailable tools:\n{tool_desc}"

        parts.append(f"<|system|>{system_msg}<|end|>")

        for msg in messages:
            if msg["role"] == "system":
                continue
            parts.append(f"<|{msg['role']}|>{msg['content']}<|end|>")

        parts.append("<|assistant|>")
        return "\n".join(parts)

    def unload(self):
        """Free model from memory."""
        try:
            import mlx.core as mx
            # mlx >= 0.22 exposes mx.clear_cache(); older builds use mx.metal.clear_cache().
            if hasattr(mx, "clear_cache"):
                mx.clear_cache()
            elif hasattr(mx, "metal") and hasattr(mx.metal, "clear_cache"):
                mx.metal.clear_cache()
        except Exception:
            pass
        self._model = None
        self._tokenizer = None
        logger.info(f"Unloaded {self.model_name}")

    @property
    def is_loaded(self) -> bool:
        return self._model is not None
