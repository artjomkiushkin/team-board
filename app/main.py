from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import auth, comments, notifications, tasks

app = FastAPI(title="Панель управления задачами команды")
app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(comments.router)
app.include_router(notifications.router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    errors = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})
