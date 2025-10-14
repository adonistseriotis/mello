#!/bin/sh

aws sts get-caller-identity
echo "Is this the correct AWS identity? (y/n)"
read answer
if [ "$answer" != "y" ]; then
  echo "Aborting deployment."
  exit 1
fi

# Define code bucket name
export CODE_BUCKET_NAME="mello-thesis-code-bucket"
# Define your stack name
export STACK_NAME="mello-thesis-stack"

aws cloudformation deploy \
  --template-file rag.yaml \
  --stack-name ${STACK_NAME} \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    LambdaCodeS3Bucket=${CODE_BUCKET_NAME} \
    IngestionLambdaS3Key=ingestion_lambda.zip \
    QueryLambdaS3Key=query_lambda.zip

echo "Deployment initiated. Check the AWS CloudFormation console for status."