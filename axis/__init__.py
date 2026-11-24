try:
    from .interface import UserInterface
except ImportError:
    UserInterface = None

__all__ = ["UserInterface"]
