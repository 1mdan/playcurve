from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import service

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI):
    service.load_model()  # швидко впасти при проблемі з моделлю
    service.cohort_curves()
    service.early_access_uplift()
    yield


app = FastAPI(title="PlayCurve", lifespan=lifespan)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/search")
def search(q: str = Query(min_length=2), limit: int = Query(10, ge=1, le=50)):
    return service.search(q, limit)


@app.get("/api/game/{appid}")
def game(appid: int):
    result = service.analyze(appid)
    if result is None:
        raise HTTPException(404, "гру не знайдено або немає історії")
    return result


@app.get("/api/insights")
def insights():
    return {"curves": service.cohort_curves(), "early_access": service.early_access_uplift()}