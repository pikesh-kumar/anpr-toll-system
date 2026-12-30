import re
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Depends, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, Float, DateTime, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session

try:
    import cv2
    import numpy as np
    import easyocr
    OCR_AVAILABLE = True
except ImportError:
    cv2 = None
    np = None
    easyocr = None
    OCR_AVAILABLE = False

# --- Database Setup (SQLite, free & local) ---
DATABASE_URL = "sqlite:///./toll.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

TOLL_FEE = 100.0        # Flat toll charge per crossing
COOLDOWN_MINUTES = 5    # Prevent double charging within 5 minutes


# --- Database Models ---
class Vehicle(Base):
    __tablename__ = "vehicles"
    id = Column(Integer, primary_key=True, index=True)
    plate_number = Column(String, unique=True, index=True, nullable=False)
    owner_name = Column(String, nullable=False)
    wallet_balance = Column(Float, default=0.0)


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    plate_number = Column(String, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String, nullable=False)  # "CHARGED", "SKIPPED_COOLDOWN", "INSUFFICIENT_BALANCE", "UNREGISTERED"
    timestamp = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)


# --- Pydantic Schemas ---
class VehicleCreate(BaseModel):
    plate_number: str
    owner_name: str
    initial_balance: float = 500.0


class TopUpRequest(BaseModel):
    amount: float


class TollScanRequest(BaseModel):
    plate_number: str


# --- FastAPI App ---
app = FastAPI(title="ANPR Automatic Toll System")

# Enable CORS so React frontend (Vercel & localhost:5173) can call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- OCR Setup (initialized only when OCR libraries are installed) ---
reader = easyocr.Reader(['en'], gpu=False) if OCR_AVAILABLE else None
DICT_CHAR_TO_INT = {'O': '0', 'I': '1', 'J': '3', 'A': '4', 'G': '6', 'S': '5', 'Z': '2'}
DICT_INT_TO_CHAR = {'0': 'O', '1': 'I', '3': 'J', '4': 'A', '6': 'G', '5': 'S', '2': 'Z'}


def clean_indian_plate(raw_text: str) -> str:
    text = re.sub(r'[^A-Z0-9]', '', raw_text.upper())
    if len(text) == 11:
        text = text[:10]
    if len(text) == 10:
        chars = list(text)
        for i in [0, 1, 4, 5]:
            if chars[i] in DICT_INT_TO_CHAR:
                chars[i] = DICT_INT_TO_CHAR[chars[i]]
        for i in [2, 3, 6, 7, 8, 9]:
            if chars[i] in DICT_CHAR_TO_INT:
                chars[i] = DICT_CHAR_TO_INT[chars[i]]
        return ''.join(chars)
    return text


def is_valid_plate(plate: str) -> bool:
    return bool(re.match(r'^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{4}$', plate))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def root():
    return {
        "message": "ANPR Toll API is running",
        "ocr_available": OCR_AVAILABLE,
    }


@app.get("/vehicles")
def get_vehicles(db: Session = Depends(get_db)):
    return db.query(Vehicle).all()


@app.post("/vehicles/register")
def register_vehicle(data: VehicleCreate, db: Session = Depends(get_db)):
    plate = data.plate_number.upper().strip()
    existing = db.query(Vehicle).filter(Vehicle.plate_number == plate).first()
    if existing:
        raise HTTPException(status_code=400, detail="Vehicle already registered.")

    vehicle = Vehicle(
        plate_number=plate,
        owner_name=data.owner_name,
        wallet_balance=data.initial_balance,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


@app.post("/vehicles/{plate_number}/topup")
def top_up_wallet(plate_number: str, req: TopUpRequest, db: Session = Depends(get_db)):
    plate = plate_number.upper().strip()
    vehicle = db.query(Vehicle).filter(Vehicle.plate_number == plate).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    if req.amount <= 0:
        raise HTTPException(status_code=400, detail="Top-up amount must be positive.")

    vehicle.wallet_balance += req.amount
    db.commit()
    db.refresh(vehicle)
    return {
        "plate_number": vehicle.plate_number,
        "new_balance": vehicle.wallet_balance,
    }


@app.post("/toll/scan")
def scan_and_deduct_toll(req: TollScanRequest, db: Session = Depends(get_db)):
    plate = req.plate_number.upper().strip()
    vehicle = db.query(Vehicle).filter(Vehicle.plate_number == plate).first()
    if not vehicle:
        tx = Transaction(plate_number=plate, amount=0.0, status="UNREGISTERED")
        db.add(tx)
        db.commit()
        return {
            "plate_number": plate,
            "status": "UNREGISTERED",
            "message": f"Vehicle '{plate}' is not registered.",
            "wallet_balance": 0.0,
        }

    # Cooldown check: avoid double charging
    cutoff_time = datetime.utcnow() - timedelta(minutes=COOLDOWN_MINUTES)
    recent_tx = (
        db.query(Transaction)
        .filter(
            Transaction.plate_number == plate,
            Transaction.status == "CHARGED",
            Transaction.timestamp >= cutoff_time,
        )
        .order_by(Transaction.timestamp.desc())
        .first()
    )

    if recent_tx:
        tx = Transaction(plate_number=plate, amount=0.0, status="SKIPPED_COOLDOWN")
        db.add(tx)
        db.commit()
        return {
            "plate_number": plate,
            "status": "SKIPPED_COOLDOWN",
            "message": f"Already charged within the last {COOLDOWN_MINUTES} minutes.",
            "wallet_balance": vehicle.wallet_balance,
        }

    # Balance check
    if vehicle.wallet_balance < TOLL_FEE:
        tx = Transaction(plate_number=plate, amount=0.0, status="INSUFFICIENT_BALANCE")
        db.add(tx)
        db.commit()
        return {
            "plate_number": plate,
            "status": "INSUFFICIENT_BALANCE",
            "message": "Not enough wallet balance to pay the toll.",
            "wallet_balance": vehicle.wallet_balance,
        }

    # Deduct toll
    vehicle.wallet_balance -= TOLL_FEE
    tx = Transaction(plate_number=plate, amount=TOLL_FEE, status="CHARGED")
    db.add(tx)
    db.commit()
    db.refresh(vehicle)

    return {
        "plate_number": plate,
        "status": "CHARGED",
        "amount_deducted": TOLL_FEE,
        "wallet_balance": vehicle.wallet_balance,
    }


@app.post("/toll/scan-image")
async def scan_image_and_deduct_toll(
    file: UploadFile = File(...), db: Session = Depends(get_db)
):
    if not OCR_AVAILABLE or reader is None:
        raise HTTPException(
            status_code=503,
            detail="Image OCR is disabled on the cloud free tier. Use manual plate scan or local camera_toll.py.",
        )

    contents = await file.read()
    np_arr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(status_code=400, detail="Invalid image file.")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    enhanced = cv2.convertScaleAbs(gray, alpha=1.5, beta=10)
    results = reader.readtext(enhanced)

    detected_plate = None
    for (_, text, _) in results:
        cleaned = clean_indian_plate(text)
        if is_valid_plate(cleaned):
            detected_plate = cleaned
            break

    if not detected_plate:
        raise HTTPException(
            status_code=400, detail="No valid Indian number plate detected in the image."
        )

    return scan_and_deduct_toll(TollScanRequest(plate_number=detected_plate), db)


@app.get("/transactions")
def get_transactions(db: Session = Depends(get_db)):
    return db.query(Transaction).order_by(Transaction.timestamp.desc()).all()