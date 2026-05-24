import json
import logging
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

from app.utils.cost_tracker import LLMCallLog

logger = logging.getLogger(__name__)

_NAMESPACE = "FinancialDocIntelligence"
_LOG_GROUP = "/financial-doc-intelligence/llm-calls"

# Free-tier budget: 10 custom metrics total. We use exactly 5.
_METRIC_LATENCY = "query_latency_ms"
_METRIC_TOKENS = "tokens_used"
_METRIC_COST = "estimated_cost_usd"
_METRIC_ACCURACY = "extraction_accuracy"
_METRIC_RPM = "requests_per_minute"


class CloudWatchMetricsLogger:
    def __init__(
        self,
        namespace: str = _NAMESPACE,
        log_group: str = _LOG_GROUP,
        region: str = "us-east-1",
    ) -> None:
        self.namespace = namespace
        self.log_group = log_group
        self._cw = boto3.client("cloudwatch", region_name=region)
        self._logs = boto3.client("logs", region_name=region)
        self._region = region
        self._ensure_log_group()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def log_llm_call(self, log: LLMCallLog) -> None:
        """Emit per-call metrics and write the full log entry to CloudWatch Logs."""
        now = datetime.now(timezone.utc)
        self._put_metrics(
            [
                {
                    "MetricName": _METRIC_LATENCY,
                    "Value": log.latency_ms,
                    "Unit": "Milliseconds",
                    "Dimensions": [{"Name": "Operation", "Value": log.operation}],
                },
                {
                    "MetricName": _METRIC_TOKENS,
                    "Value": log.prompt_tokens + log.completion_tokens,
                    "Unit": "Count",
                    "Dimensions": [{"Name": "Model", "Value": log.model}],
                },
                {
                    "MetricName": _METRIC_COST,
                    "Value": log.cost_usd,
                    "Unit": "None",
                    "Dimensions": [{"Name": "Model", "Value": log.model}],
                },
            ],
            timestamp=now,
        )
        self._write_log(
            {
                "timestamp": now.isoformat(),
                "model": log.model,
                "operation": log.operation,
                "prompt_tokens": log.prompt_tokens,
                "completion_tokens": log.completion_tokens,
                "latency_ms": log.latency_ms,
                "cost_usd": log.cost_usd,
            }
        )

    def record_extraction_accuracy(self, accuracy: float, doc_type: str = "unknown") -> None:
        """Log a 0–1 accuracy score for a single extraction result."""
        self._put_metrics(
            [
                {
                    "MetricName": _METRIC_ACCURACY,
                    "Value": accuracy,
                    "Unit": "None",
                    "Dimensions": [{"Name": "DocType", "Value": doc_type}],
                }
            ]
        )

    def record_requests_per_minute(self, rpm: float, operation: str = "all") -> None:
        """Publish a pre-computed RPM value (caller is responsible for the window)."""
        self._put_metrics(
            [
                {
                    "MetricName": _METRIC_RPM,
                    "Value": rpm,
                    "Unit": "Count/Second",
                    "Dimensions": [{"Name": "Operation", "Value": operation}],
                }
            ]
        )

    def create_dashboard(self, dashboard_name: str = "FinancialDocIntelligence") -> None:
        """Create (or replace) a CloudWatch dashboard with all 5 monitored metrics."""
        body = self._build_dashboard_body()
        self._cw.put_dashboard(
            DashboardName=dashboard_name,
            DashboardBody=json.dumps(body),
        )
        logger.info("CloudWatch dashboard '%s' created/updated", dashboard_name)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _ensure_log_group(self) -> None:
        try:
            self._logs.create_log_group(logGroupName=self.log_group)
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ResourceAlreadyExistsException":
                raise

    def _put_metrics(
        self,
        metric_data: list[dict],
        timestamp: datetime | None = None,
    ) -> None:
        ts = timestamp or datetime.now(timezone.utc)
        for item in metric_data:
            item.setdefault("Timestamp", ts)
        try:
            self._cw.put_metric_data(Namespace=self.namespace, MetricData=metric_data)
        except ClientError:
            logger.exception("Failed to put CloudWatch metrics")

    def _write_log(self, record: dict) -> None:
        stream = datetime.now(timezone.utc).strftime("%Y/%m/%d")
        try:
            self._logs.create_log_stream(
                logGroupName=self.log_group, logStreamName=stream
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ResourceAlreadyExistsException":
                logger.exception("Failed to create log stream")
                return

        epoch_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        try:
            self._logs.put_log_events(
                logGroupName=self.log_group,
                logStreamName=stream,
                logEvents=[{"timestamp": epoch_ms, "message": json.dumps(record)}],
            )
        except ClientError:
            logger.exception("Failed to write CloudWatch log event")

    def _build_dashboard_body(self) -> dict:
        r = self._region
        ns = self.namespace
        widgets = [
            _widget(
                "Query Latency (ms)",
                [[ns, _METRIC_LATENCY, "Operation", "query"]],
                0, 0, "Average",
            ),
            _widget(
                "Tokens Used",
                [[ns, _METRIC_TOKENS, "Model", "llama-3.1-8b-instant"]],
                12, 0, "Sum",
            ),
            _widget(
                "Estimated Cost (USD)",
                [[ns, _METRIC_COST, "Model", "llama-3.1-8b-instant"]],
                0, 6, "Sum",
            ),
            _widget(
                "Extraction Accuracy",
                [[ns, _METRIC_ACCURACY, "DocType", "unknown"]],
                12, 6, "Average",
            ),
            _widget(
                "Requests per Minute",
                [[ns, _METRIC_RPM, "Operation", "all"]],
                0, 12, "Average",
            ),
        ]
        return {"widgets": widgets}


def _widget(
    title: str,
    metrics: list[list],
    x: int,
    y: int,
    stat: str,
) -> dict:
    return {
        "type": "metric",
        "x": x,
        "y": y,
        "width": 12,
        "height": 6,
        "properties": {
            "title": title,
            "metrics": metrics,
            "period": 300,
            "stat": stat,
            "view": "timeSeries",
        },
    }
