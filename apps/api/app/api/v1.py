from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.auth.router import users_router
from app.modules.collection.router import router as collection_router
from app.modules.dictionary.router import router as dictionary_router
from app.modules.learning.router import router as learning_router
from app.modules.review.router import router as review_router
from app.modules.statistics.router import router as statistics_router
from app.modules.tracker.router import router as tracker_router
from app.modules.vocabulary.router import router as vocabulary_router
from app.modules.vocabulary.router import topics_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(dictionary_router)
router.include_router(vocabulary_router)
router.include_router(topics_router)
router.include_router(collection_router)
router.include_router(learning_router)
router.include_router(review_router)
router.include_router(tracker_router)
router.include_router(statistics_router)
