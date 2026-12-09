"""Pydantic schemas for the public AI service contract.

The contract is documented in `docs/API-CONTRACT.md`. These models are the
single source of truth for request validation and OpenAPI examples.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ChatMode = Literal["rag", "non_rag", "fallback_only"]
SimulationMode = Literal["timeout", "quota_exceeded"]
IntentMode = Literal["gemini_few_shot", "gemini_zero_shot", "local_tfidf"]
RoomStatus = Literal["tersedia", "terisi", "belum_terkonfirmasi"]


class Meta(BaseModel):
    request_id: str = Field(..., examples=["req_01HXYZ"])
    timestamp: str = Field(..., examples=["2026-11-14T08:00:00Z"])
    latency_ms: float = Field(..., ge=0, examples=[142.5])


class ErrorBody(BaseModel):
    code: str = Field(..., examples=["INVALID_INPUT"])
    message: str = Field(..., examples=["Pesan tidak boleh kosong."])
    details: list[Any] = Field(default_factory=list)


class ApiResponse(BaseModel):
    success: bool
    data: Any | None = None
    error: ErrorBody | None = None
    meta: Meta


class HealthData(BaseModel):
    status: Literal["ok", "degraded"]
    service: str = "kost-umik-susi-ai"
    version: str
    price_model_version: str | None = None
    intent_model_version: str | None = None
    index_version: str | None = None
    gemini_configured: bool = False
    rooms_total: int = 0
    rooms_available: int = 0
    corpus_docs: int = 0
    checks: dict[str, bool] = Field(default_factory=dict)


class HistoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class ChatContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_code: str | None = Field(default=None, pattern=r"^[AB](?:[1-9]|1[0-2])$")


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "session_id": "demo-session-1",
                "message": "Ada kamar AC yang kosong?",
                "history": [],
                "context": {"room_code": "A1"},
                "mode": "rag",
                "simulate": None,
            }
        },
    )

    session_id: str | None = Field(default=None, max_length=120)
    message: str = Field(..., min_length=1, max_length=1000)
    history: list[HistoryItem] = Field(default_factory=list, max_length=12)
    context: ChatContext | None = None
    mode: ChatMode = "rag"
    simulate: SimulationMode | None = None

    @field_validator("message")
    @classmethod
    def _strip_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Pesan tidak boleh kosong.")
        return value


class SourceItem(BaseModel):
    doc_id: str
    type: str
    title: str
    score: float = 0.0
    updated_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatData(BaseModel):
    reply: str
    intent: str
    confidence: float = Field(..., ge=0, le=1)
    sources: list[SourceItem] = Field(default_factory=list)
    fallback: bool = False
    mode: ChatMode = "rag"
    latency_ms: float = 0.0
    request_id: str


class ClassifyIntentRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {"text": "Harga kamar AC berapa?", "mode": "local_tfidf"}
        },
    )

    text: str = Field(..., min_length=1, max_length=1000)
    mode: IntentMode = "local_tfidf"

    @field_validator("text")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Teks tidak boleh kosong.")
        return value


class IntentScore(BaseModel):
    intent: str
    score: float = Field(..., ge=0, le=1)


class ClassifyIntentData(BaseModel):
    intent: str
    confidence: float = Field(..., ge=0, le=1)
    reason: str
    top_k: list[IntentScore] = Field(default_factory=list)
    fallback: bool = False
    mode: IntentMode = "local_tfidf"
    latency_ms: float = 0.0


class PredictPriceRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "province": "Jawa Timur",
                "city": "Kota Surabaya",
                "subdistrict": "Rungkut",
                "nearest_campus": "UPN_Veteran",
                "dist_nearest_campus_km": 1.1,
                "gender_label": "putra",
                "kost_type_bucket": "standar",
                "size_m2": 12.0,
                "length_m": 3.0,
                "width_m": 4.0,
                "building_year": 2018,
                "facilities": ["AC", "Kasur", "WiFi", "K. Mandi Dalam"],
                "shared_facilities": ["CCTV", "Parkir Motor", "Kunci Gerbang"],
                "near_facilities": ["near_minimarket", "near_kampus"],
                "facility_flags": {"fac_room_ac": True, "fac_bath_k_mandi_dalam": True},
                "has_ac": True,
                "has_private_bathroom": True,
                "has_wifi": True,
                "has_hot_water": False,
                "has_car_parking": False,
                "is_furnished": True,
            }
        },
    )

    province: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=80)
    subdistrict: str = Field(..., min_length=2, max_length=80)
    nearest_campus: str | None = Field(default=None, max_length=40)
    dist_nearest_campus_km: float | None = Field(default=None, ge=0, le=30)
    gender_label: str = Field(default="putra", max_length=20)
    kost_type_bucket: str = Field(default="standar", max_length=40)
    electricity_included: Literal["termasuk", "tidak", "tidak_diketahui"] | None = None
    size_m2: float | None = Field(default=None, ge=4, le=100)
    length_m: float | None = Field(default=None, ge=1, le=20)
    width_m: float | None = Field(default=None, ge=1, le=20)
    building_year: int | None = Field(default=None, ge=1900, le=2030)
    facilities: list[str] = Field(default_factory=list, max_length=40)
    shared_facilities: list[str] = Field(default_factory=list, max_length=40)
    near_facilities: list[str] = Field(default_factory=list, max_length=12)
    facility_flags: dict[str, bool] = Field(default_factory=dict)
    has_ac: bool | None = None
    has_private_bathroom: bool | None = None
    has_wifi: bool | None = None
    has_hot_water: bool | None = None
    has_car_parking: bool | None = None
    is_furnished: bool | None = None


class PriceRange(BaseModel):
    low: int
    high: int


class PriceContribution(BaseModel):
    feature: str
    impact: int


class ResolvedRegion(BaseModel):
    province: str
    city: str
    subdistrict: str
    nearest_campus: str
    dist_nearest_campus_km: float


class PredictPriceData(BaseModel):
    predicted_price: int
    currency: Literal["IDR"] = "IDR"
    range: PriceRange
    model_version: str
    feature_contributions: list[PriceContribution] = Field(default_factory=list)
    disclaimer: str
    resolved_region: ResolvedRegion | None = None
    active_feature_count: int | None = None
    assumed_absent_count: int | None = None


class RoomAnalysisItem(BaseModel):
    room_code: str
    room_type: str
    house: str
    floor: int
    gender: str
    size_m2: float
    status: RoomStatus
    has_ac: bool
    facilities: list[str]
    actual_dummy_price: int
    predicted_market_price: int | None = None
    price_diff: int | None = None
    market_positioning: str | None = None
    cluster_label: str | None = None
    cluster_id: int | None = None
    is_dummy: bool = True
    updated_at: str | None = None


class RoomsAnalysisMeta(BaseModel):
    rooms_total: int
    rooms_available: int
    is_dummy: bool
    price_model_version: str | None = None
    cluster_model_version: str | None = None


class RoomsAnalysisData(BaseModel):
    rooms: list[RoomAnalysisItem]
    meta: RoomsAnalysisMeta


class RetrieveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


class RetrieveResult(BaseModel):
    doc_id: str
    type: str
    title: str
    text: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrieveData(BaseModel):
    query: str
    results: list[RetrieveResult]


class SimulateRequest(BaseModel):
    """Internal helper for the UI resilience panel."""

    mode: SimulationMode


def utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()
