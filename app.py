from contextlib import asynccontextmanager
from typing import AsyncGenerator

from dotenv import load_dotenv
from fastapi import FastAPI

from src.dependencies.auth import verify_credentials
from src.routes import convert, health

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    yield


app = FastAPI(
    title="lift&coast",
    version="0.1.0",
    description="lift&coast Application",
    lifespan=lifespan,
)

app.include_router(health.router, prefix="/api/v1")
app.include_router(convert.router, prefix="/api/v1")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
