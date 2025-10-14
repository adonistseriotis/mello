#!/bin/sh
aws sts get-caller-identity
echo "Is this the correct AWS identity? (y/n)"
read answer
if [ "$answer" != "y" ]; then
  echo "Aborting deployment."
  exit 1
fi
export CODE_BUCKET_NAME="mello-thesis-code-bucket"

# --- Package the Ingestion Lambda ---
mkdir -p package_ingestion
pip install -r requirements.txt --target ./package_ingestion
cp ingestion_lambda.py ./package_ingestion/
cd package_ingestion
zip -r ../ingestion_lambda.zip .
cd ..

# --- Package the Query Lambda ---
mkdir -p package_query
pip install -r requirements.txt --target ./package_query
cp query_lambda.py ./package_query/
cd package_query
zip -r ../query_lambda.zip .
cd ..

echo "Lambda packages created: ingestion_lambda.zip and query_lambda.zip"

# Upload the zip files
aws s3 cp ingestion_lambda.zip s3://${CODE_BUCKET_NAME}/ingestion_lambda.zip
aws s3 cp query_lambda.zip s3://${CODE_BUCKET_NAME}/query_lambda.zip

echo "Lambda code uploaded to s3://${CODE_BUCKET_NAME}"

aws lambda update-function-code \
  --function-name RAG-PDF-Ingestion-Function \
  --s3-bucket ${CODE_BUCKET_NAME} \
  --s3-key ingestion_lambda.zip

# Update the Query Lambda
aws lambda update-function-code \
  --function-name RAG-Query-Function \
  --s3-bucket ${CODE_BUCKET_NAME} \
  --s3-key query_lambda.zip

echo "Updated lambda functions"