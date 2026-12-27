"""AgentKernel, a local-first runtime for checkpointed agent jobs."""

__version__ = "0.2.0a1"

from .recording import RunRecorder

__all__ = ["RunRecorder", "__version__"]
