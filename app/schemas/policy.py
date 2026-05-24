from pydantic import BaseModel, ConfigDict


class PolicyExtraction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    policy_type: str | None = None
    insured_name: str | None = None
    coverage_amount: float | None = None
    premium: float | None = None
    effective_date: str | None = None
    expiration_date: str | None = None
