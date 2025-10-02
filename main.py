from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from datetime import datetime, timedelta
from jose import jwt, JWTError

# ================= DATABASE SETUP =================
DATABASE_URL = "sqlite:///./students.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# ================= ORM MODEL =================
class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    student_id = Column(Integer, index=True)
    name = Column(String)
    subject = Column(String)
    marks = Column(Integer)

# Create tables
Base.metadata.create_all(bind=engine)

# Insert sample data (first run only)
with SessionLocal() as db:
    if db.query(Student).count() == 0:
        db.add_all([
            Student(student_id=101, name="John", subject="Math", marks=89),
            Student(student_id=101, name="John", subject="Hindi", marks=99),
            Student(student_id=102, name="Alice", subject="Math", marks=79),
            Student(student_id=102, name="Alice", subject="English", marks=100),
        ])
        db.commit()

# ==== JWT SETUP =====
SECRET_KEY = "MY_SECRET"
ALGORITHM = "HS256"
TOKEN_VALIDITY_MINUTES = 15

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

def create_token(student_id: int):
    expire = datetime.utcnow() + timedelta(minutes=TOKEN_VALIDITY_MINUTES)
    return jwt.encode({"sub": str(student_id), "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

# ==== FASTAPI APP =====
app = FastAPI()

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ======= Pydantic Models ======
class LoginRequest(BaseModel):
    student_id: int

# ===== ROUTES ======
@app.post("/login")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.student_id == request.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    token = create_token(request.student_id)
    return {"access_token": token, "token_type": "bearer"}

@app.get("/results")
def get_results(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    student_id = int(payload.get("sub"))
    records = db.query(Student).filter(Student.student_id == student_id).all()
    if not records:
        raise HTTPException(status_code=404, detail="No results found")

    return {
        "student_id": student_id,
        "name": records[0].name,
        "subjects": [{"subject": r.subject, "marks": r.marks} for r in records]
    }
