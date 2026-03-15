from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.upload import router as upload_router
from api.analyze import router as analyze_router
from api.query import router as query_router
from api.insights import router as insights_router
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="AI BI Dashboard API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def log_requests(request, call_next):
    print(f"DEBUG: Request {request.method} {request.url}")
    print(f"DEBUG: Headers: {dict(request.headers)}")
    response = await call_next(request)
    print(f"DEBUG: Response status: {response.status_code}")
    return response

app.include_router(upload_router, prefix="/api")
app.include_router(analyze_router, prefix="/api")
app.include_router(query_router, prefix="/api")
app.include_router(insights_router, prefix="/api")


@app.get("/")
async def root():
    return {"message": "AI BI Dashboard API is running"}
