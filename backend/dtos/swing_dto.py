from typing import Literal, Optional

from pydantic import BaseModel

SwingIndex = Literal["nifty50", "next50", "nifty100", "midcap150", "smallcap250", "nifty500"]
SwingVerdict = Literal["BUY", "WATCH", "DONT_BUY"]


class SwingScanRequest(BaseModel):
    index: SwingIndex = "nifty100"


class SwingSetupDTO(BaseModel):
    key: str
    name: str
    description: str
    watchOnly: bool


class SwingStockDTO(BaseModel):
    symbol: str
    name: str
    industry: str
    verdict: SwingVerdict
    reason: str
    # Keys of every setup that matched; empty for most stocks on most days.
    setups: list[str] = []
    barDate: str
    close: float
    triggerLevel: Optional[float] = None
    # The price the stop and target are measured from: the close for a BUY, the
    # trigger for a WATCH. All three are blank for a DONT_BUY.
    entryPrice: Optional[float] = None
    stopLoss: Optional[float] = None
    targetPrice: Optional[float] = None
    volumeX: Optional[float] = None
    relativeStrength: Optional[float] = None
    turnoverCr: Optional[float] = None


class SwingFailureDTO(BaseModel):
    symbol: str
    reason: str
    # False when scanning again cannot help, e.g. a newly listed stock.
    retryable: bool = True


class SwingScanDTO(BaseModel):
    index: SwingIndex
    status: Literal["IDLE", "RUNNING", "DONE", "FAILED"] = "IDLE"
    total: int = 0
    processed: int = 0
    asOfBar: Optional[str] = None
    finishedAt: Optional[str] = None
    # From this time on, a new scan downloads new prices and replaces this one.
    refreshAfter: Optional[str] = None
    # True when NSE did not answer and the saved copy of the list was used.
    usedSavedList: bool = False
    # On a DONE scan this means a later refresh failed and this is the older one.
    errorMessage: Optional[str] = None
    failures: list[SwingFailureDTO] = []
    stocks: list[SwingStockDTO] = []
