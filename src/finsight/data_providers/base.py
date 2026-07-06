from abc import ABC, abstractmethod
from typing import Optional
from finsight.models import RawDataBundle, UserRequest


class DataProvider(ABC):
    @abstractmethod
    def fetch_data(self, request: UserRequest) -> RawDataBundle:
        pass
