from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import httpx
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import matplotlib.pyplot as plt
import io

app = FastAPI()
# CORS Middleware (optional if serving frontend from FastAPI itself)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # or ["http://127.0.0.1:8000"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----------------------------
# Data Model
# ----------------------------
class Launch(BaseModel):
    flight_number: int
    name: str
    year: int
    success: Optional[bool]
    payloads: List[str]

# ----------------------------
# Fetch Data from SpaceX API
# ----------------------------
async def fetch_launch_data():
    url = "https://api.spacexdata.com/v4/launches"
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"HTTP error: {str(e)}")

# ----------------------------
# Endpoint: /launches
# ----------------------------
@app.get("/launches", response_model=List[Launch])
async def get_launches(year: Optional[int] = None):
    launches = await fetch_launch_data()
    processed = []

    for launch in launches:
        try:
            date_str = launch.get("date_utc")
            launch_year = datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%S.%fZ").year if date_str else None
            if year is None or launch_year == year:
                processed.append(Launch(
                    flight_number=launch.get("flight_number"),
                    name=launch.get("name"),
                    year=launch_year,
                    success=launch.get("success"),
                    payloads=launch.get("payloads", [])
                ))
        except Exception as e:
            print(f"Error processing launch: {e}")
            continue

    return processed

# ----------------------------
# Endpoint: /success-rates
# ----------------------------
@app.get("/success-rates")
async def success_rates(year: Optional[int] = None):
    launches = await get_launches(year)
    total = len(launches)
    if total == 0:
        return {"success_rate": 0, "failure_rate": 0}

    success_count = sum(1 for l in launches if l.success)
    failure_count = total - success_count
    return {
        "success_rate": (success_count / total) * 100,
        "failure_rate": (failure_count / total) * 100
    }

# ----------------------------
# Endpoint: /pie-chart
# ----------------------------
@app.get("/pie-chart")
async def pie_chart(year: Optional[int] = None):
    launches = await get_launches(year)
    success_count = sum(1 for l in launches if l.success)
    failure_count = len(launches) - success_count

    labels = ["Success", "Failure"]
    sizes = [success_count, failure_count]
    colors = ["#3498db", "#e74c3c"]

    plt.figure(figsize=(5, 5))
    plt.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=140, colors=colors)
    plt.title("Success vs Failure")

    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    plt.close()
    buf.seek(0)

    return StreamingResponse(buf, media_type="image/png")

# ----------------------------
# Endpoint: /bar-chart
# ----------------------------
@app.get("/bar-chart")
async def bar_chart(year: Optional[int] = None):
    launches = await fetch_launch_data()
    yearly_counts = {}

    for launch in launches:
        try:
            date_str = launch.get("date_utc")
            launch_year = datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%S.%fZ").year if date_str else None
            if year is None or launch_year == year:
                yearly_counts[launch_year] = yearly_counts.get(launch_year, 0) + 1
        except:
            continue

    years = list(yearly_counts.keys())
    counts = list(yearly_counts.values())

    plt.figure(figsize=(6, 4))
    plt.bar(years, counts, color="#3498db")
    plt.title("Launches per Year")
    plt.xlabel("Year")
    plt.ylabel("Launches")

    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    plt.close()
    buf.seek(0)

    return StreamingResponse(buf, media_type="image/png")

# ----------------------------
# Serve Frontend
# ----------------------------
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
