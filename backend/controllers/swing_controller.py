from fastapi import APIRouter, Depends

from dtos.swing_dto import SwingIndex, SwingScanDTO, SwingScanRequest, SwingSetupDTO
from security import get_current_user
from services import swing_scan_service

router = APIRouter(
    prefix="/api/swing", tags=["swing"], dependencies=[Depends(get_current_user)]
)


@router.get("/setups", response_model=list[SwingSetupDTO])
def list_setups():
    return swing_scan_service.list_setups()


@router.post("/scan", response_model=SwingScanDTO)
def start_scan(req: SwingScanRequest):
    return swing_scan_service.start_scan(req.index)


@router.get("/scan", response_model=SwingScanDTO)
def get_scan(index: SwingIndex = "nifty100"):
    return swing_scan_service.get_scan(index)
