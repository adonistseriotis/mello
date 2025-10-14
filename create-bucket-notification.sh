#!/bin/sh
aws s3api put-bucket-notification-configuration \
  --bucket rag-pdf-source-$(aws sts get-caller-identity --query Account --output text) \
  --notification-configuration '{
    "LambdaFunctionConfigurations": [{
      "LambdaFunctionArn": "'"$(aws cloudformation describe-stacks --stack-name mello-thesis-stack --query 'Stacks[0].Outputs[?OutputKey==`IngestionLambdaArn`].OutputValue' --output text)"'",    
      "Events": ["s3:ObjectCreated:*"]
    }]
  }'