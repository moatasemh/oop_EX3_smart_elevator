from abc import ABC, abstractmethod
from models.request import Request


class RequestProvider(ABC):
    @abstractmethod
    def get_requests(self) -> list[Request]:
        """מחזיר רשימה ממוינת ומאומתת של בקשות לסימולציה."""
        pass