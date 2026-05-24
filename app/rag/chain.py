import time

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_core.outputs import LLMResult
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

from app.ingestion.chunker import DocumentChunk
from app.utils.cost_tracker import LLMCallLog, make_log

_MODEL = "llama-3.1-8b-instant"


class _TokenCallback(BaseCallbackHandler):
    """Captures token usage from Groq's usage_metadata on each LLM call."""

    def __init__(self) -> None:
        super().__init__()
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def on_llm_end(self, response: LLMResult, **kwargs) -> None:
        for gen_list in response.generations:
            for gen in gen_list:
                msg = getattr(gen, "message", None)
                um = getattr(msg, "usage_metadata", None) or {}
                self.prompt_tokens += um.get("input_tokens", 0)
                self.completion_tokens += um.get("output_tokens", 0)


def _llm(temperature: float = 0) -> ChatGroq:
    # Reads GROQ_API_KEY from the environment automatically
    return ChatGroq(model=_MODEL, temperature=temperature)


# ── Extraction chain ───────────────────────────────────────────────────────────

_EXTRACTION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are a financial document analyst. Extract key financial figures from the "
        "provided text. Return a JSON object with exactly these fields:\n"
        "  revenue, net_income, total_assets, total_liabilities — numbers or null;\n"
        "  currency — string such as 'USD';\n"
        "  period — string such as 'FY2023'.\n"
        "Set any field you cannot find to null."
    )),
    ("human", "Extract financial data from this text:\n\n{context}"),
])

_BS_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are a financial document analyst. Extract balance sheet figures from the "
        "provided text. Return a JSON object with exactly these fields:\n"
        "  total_assets, current_assets, total_liabilities, current_liabilities, "
        "shareholders_equity, cash_and_equivalents — numbers or null;\n"
        "  currency — string such as 'USD';\n"
        "  period — string such as 'FY2023'.\n"
        "Set any field you cannot find to null."
    )),
    ("human", "Extract balance sheet data from this text:\n\n{context}"),
])

_INSURANCE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are an insurance document analyst. Extract policy details from the "
        "provided text. Return a JSON object with exactly these fields:\n"
        "  policy_number, insured_entity, coverage_type — strings or null;\n"
        "  coverage_limit, deductible, annual_premium — numbers or null;\n"
        "  effective_date, expiry_date — date strings (YYYY-MM-DD) or null;\n"
        "  currency — string such as 'USD'.\n"
        "Set any field you cannot find to null."
    )),
    ("human", "Extract insurance policy data from this text:\n\n{context}"),
])

_EXTRACT_PROMPTS = {
    "pl": _EXTRACTION_PROMPT,
    "balance_sheet": _BS_PROMPT,
    "insurance": _INSURANCE_PROMPT,
}


def extraction_chain(context: str, schema_type: str = "pl") -> tuple[dict, LLMCallLog]:
    cb = _TokenCallback()
    llm = _llm().bind(response_format={"type": "json_object"})
    prompt = _EXTRACT_PROMPTS.get(schema_type, _EXTRACTION_PROMPT)
    chain = prompt | llm | JsonOutputParser()
    t0 = time.monotonic()
    result = chain.invoke({"context": context}, config={"callbacks": [cb]})
    return result, make_log(
        _MODEL, "extraction", cb.prompt_tokens, cb.completion_tokens,
        (time.monotonic() - t0) * 1000,
    )


# ── Query chain ────────────────────────────────────────────────────────────────

_QUERY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are a financial document analyst. Answer the question using only the "
        "provided context. Cite every source as [Source: <filename>, p.<page>]. "
        "If the answer cannot be found in the context, say so explicitly."
    )),
    ("human", "Context:\n{context}\n\nQuestion: {question}"),
])


def query_chain(
    question: str, chunks: list[DocumentChunk]
) -> tuple[str, LLMCallLog]:
    cb = _TokenCallback()
    context = "\n\n---\n\n".join(
        f"[Source: {c.source_file}, p.{c.page_number}]\n{c.text}" for c in chunks
    )
    chain = _QUERY_PROMPT | _llm() | StrOutputParser()
    t0 = time.monotonic()
    result = chain.invoke(
        {"context": context, "question": question}, config={"callbacks": [cb]}
    )
    return result, make_log(
        _MODEL, "query", cb.prompt_tokens, cb.completion_tokens,
        (time.monotonic() - t0) * 1000,
    )


# ── Summarize chain ────────────────────────────────────────────────────────────

_SUMMARIZE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are a senior financial analyst creating executive summaries. "
        "Structure your response with exactly these four sections:\n"
        "1. OVERVIEW: 2–3 sentences on the entity and document period.\n"
        "2. KEY METRICS: bulleted list of the most important financial figures.\n"
        "3. RISK FLAGS: bulleted list of risks or anomalies, each prefixed with ⚠️.\n"
        "4. CONCLUSION: 1–2 sentence overall assessment."
    )),
    ("human", "Summarize this financial document:\n\n{context}"),
])

_BRIEF_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are a financial analyst. Write a 100-word overview of the document. "
        "Cover the entity, period, and the single most important financial takeaway. "
        "Be concise — do not exceed 100 words."
    )),
    ("human", "Summarize this financial document:\n\n{context}"),
])

_RISK_PROMPT = ChatPromptTemplate.from_messages([
    ("system", (
        "You are a risk analyst reviewing a financial document. "
        "Identify every material risk present. "
        "Prefix each finding with ⚠️. "
        "Cover all four risk dimensions: liquidity, leverage, operational, and market risks. "
        "Be thorough — missing a risk is worse than over-reporting."
    )),
    ("human", "Analyse risks in this financial document:\n\n{context}"),
])

_SUMMARIZE_PROMPTS = {
    "executive": _SUMMARIZE_PROMPT,
    "brief": _BRIEF_PROMPT,
    "risk_focused": _RISK_PROMPT,
}


def summarize_chain(context: str, mode: str = "executive") -> tuple[str, LLMCallLog]:
    cb = _TokenCallback()
    prompt = _SUMMARIZE_PROMPTS.get(mode, _SUMMARIZE_PROMPT)
    chain = prompt | _llm() | StrOutputParser()
    t0 = time.monotonic()
    result = chain.invoke({"context": context}, config={"callbacks": [cb]})
    return result, make_log(
        _MODEL, "summarize", cb.prompt_tokens, cb.completion_tokens,
        (time.monotonic() - t0) * 1000,
    )
