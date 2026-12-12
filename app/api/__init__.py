from typing import Annotated

from fastapi import Path

from app.constants import MAX_INT32

PathId = Annotated[int, Path(gt=0, le=MAX_INT32)]
