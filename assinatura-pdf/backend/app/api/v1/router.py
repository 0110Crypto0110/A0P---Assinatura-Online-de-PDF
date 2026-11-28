from fastapi import APIRouter

from app.api.v1 import account, auth, documents, passkeys

router = APIRouter()
router.include_router(auth.router)
router.include_router(account.router)
router.include_router(documents.router)
router.include_router(passkeys.router)


@router.get("/health")
def health():
    return {"status": "ok"}
