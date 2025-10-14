#!/bin/sh

aws sts get-caller-identity
echo "Is this the correct AWS identity? (y/n)"
read answer
if [ "$answer" != "y" ]; then
  echo "Aborting deployment."
  exit 1
fi

export CODE_BUCKET_NAME="mello-thesis-code-bucket"
export AWS_REGION="eu-central-1"

# Create the bucket
aws s3 mb s3://${CODE_BUCKET_NAME} --region ${AWS_REGION}