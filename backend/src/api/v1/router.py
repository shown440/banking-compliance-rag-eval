"""Assembles the v1 router.

Registration order is also the order endpoints appear in ``/docs``, so it
is arranged to read as a tour of the system: what it is, what it knows,
what you can ask it, how well it works, and who did what.

/docs-এ endpoint-এর ক্রম এখান থেকেই আসে, তাই সাজানো হয়েছে যেন পড়লে
সিস্টেমটা ধাপে ধাপে বোঝা যায়।
"""

from __future__ import annotations

from fastapi import APIRouter

from src.audit import router as audit_router
from src.auth import router as auth_router
from src.corpus import router as corpus_router
from src.harness import ablation_router, feedback_router
from src.harness import router as harness_router
from src.meta import router as meta_router
from src.rag import routes as rag_routes

api_router = APIRouter()

api_router.include_router(meta_router.router)  # what this is
api_router.include_router(auth_router.router)  # who you are
api_router.include_router(corpus_router.router)  # what it knows
api_router.include_router(rag_routes.router)  # what you can ask
api_router.include_router(harness_router.router)  # how well it works
api_router.include_router(ablation_router.router)  # which choices earned their place
api_router.include_router(feedback_router.router)  # where the next labels come from
api_router.include_router(audit_router.router)  # who did what

__all__ = ["api_router"]
