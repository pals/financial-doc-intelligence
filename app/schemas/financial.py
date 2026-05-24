from pydantic import BaseModel, ConfigDict


class FinancialExtraction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    revenue: float | None = None
    net_income: float | None = None
    total_assets: float | None = None
    total_liabilities: float | None = None
    currency: str | None = None
    period: str | None = None


class BalanceSheetExtraction(BaseModel):
    total_assets: float | None = None
    current_assets: float | None = None
    total_liabilities: float | None = None
    current_liabilities: float | None = None
    shareholders_equity: float | None = None
    cash_and_equivalents: float | None = None
    currency: str | None = None
    period: str | None = None


class InsuranceExtraction(BaseModel):
    policy_number: str | None = None
    insured_entity: str | None = None
    coverage_type: str | None = None
    coverage_limit: float | None = None
    deductible: float | None = None
    annual_premium: float | None = None
    effective_date: str | None = None
    expiry_date: str | None = None
    currency: str | None = None


class ExtractRequest(BaseModel):
    doc_id: str
    schema_type: str = "pl"


class ExtractResponse(BaseModel):
    doc_id: str
    extraction: dict
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float
