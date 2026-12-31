import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.database.connection import engine, Base
from backend.app.core.session_manager import session_manager
from backend.app.api.routes import router as api_router
from backend.app.api.websocket import ws_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("agora.main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Cria tabelas SQLite e inicializa a sessão
    logger.info(f"Iniciando {settings.APP_NAME} v{settings.APP_VERSION} no modo {'Demonstração' if settings.DEMO_MODE else 'Produção'}...")
    Base.metadata.create_all(bind=engine)
    await session_manager.start()
    logger.info("Backend Ágora inicializado com sucesso.")
    yield
    # Shutdown
    logger.info("Encerrando serviços do Ágora...")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from pathlib import Path
from fastapi.staticfiles import StaticFiles

app.include_router(api_router)
app.include_router(ws_router)

# Monta arquivos estáticos do frontend React compilado
dist_path = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if dist_path.exists():
    app.mount("/", StaticFiles(directory=str(dist_path), html=True), name="static")
else:
    @app.get("/")
    def read_root():
        return {
            "status": "online",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "mode": "demonstracao" if settings.DEMO_MODE else "real"
        }

