"""チャネルアダプターの抽象基底クラス"""
from abc import ABC, abstractmethod

from ..models import Inquiry


class BaseChannelAdapter(ABC):
    @abstractmethod
    def fetch(self) -> list[Inquiry]:
        """未処理のメッセージを取得して Inquiry リストとして返す"""
        ...
