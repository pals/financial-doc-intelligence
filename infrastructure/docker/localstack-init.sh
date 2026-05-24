#!/bin/bash
# Runs inside LocalStack once it is healthy (mounted at /etc/localstack/init/ready.d/).
# Creates the S3 bucket and DynamoDB table expected by the application.
set -euo pipefail

ENDPOINT="http://localhost:4566"
BUCKET="${S3_BUCKET_NAME:-financial-doc-intelligence}"
TABLE="${DYNAMODB_TABLE:-financial-doc-jobs}"
REGION="${AWS_DEFAULT_REGION:-us-east-1}"

echo "[localstack-init] Creating S3 bucket: $BUCKET"
aws --endpoint-url "$ENDPOINT" s3 mb "s3://${BUCKET}" --region "$REGION" 2>/dev/null \
    || echo "[localstack-init] Bucket already exists — skipping"

echo "[localstack-init] Creating DynamoDB table: $TABLE"
aws --endpoint-url "$ENDPOINT" dynamodb create-table \
    --table-name "$TABLE" \
    --attribute-definitions AttributeName=job_id,AttributeType=S \
    --key-schema AttributeName=job_id,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null \
    || echo "[localstack-init] Table already exists — skipping"

echo "[localstack-init] Done. bucket=$BUCKET table=$TABLE region=$REGION"
