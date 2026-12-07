from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .core.config import settings
from .core.db import Base, engine
from .api import auth, collections, dictionary, review, vocabulary


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="LexiTrack API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
api = "/api/v1"
app.include_router(auth.router, prefix=api)
app.include_router(vocabulary.router, prefix=api)
app.include_router(collections.router, prefix=api)
app.include_router(review.router, prefix=api)
app.include_router(dictionary.router, prefix=api)


@app.get("/health")
def health():
    return {"status": "ok", "service": "lexitrack-api"}

