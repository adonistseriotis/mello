#!/bin/sh

# Install awscurl if you don't have it
# pip install awscurl

export OPENSEARCH_COLLECTION_NAME=pdf-rag-collection
export OPENSEARCH_INDEX_NAME=pdf_index
# Get the collection endpoint
export OPENSEARCH_ENDPOINT=$(aws cloudformation describe-stacks --stack-name mello-thesis-stack --query 'Stacks[0].Outputs[?OutputKey==`OpenSearchCollectionEndpoint`].OutputValue' --output text)

# Create the index using awscurl which handles AWS Signature V4
awscurl -X PUT "${OPENSEARCH_ENDPOINT}/${OPENSEARCH_INDEX_NAME}" \
  --service aoss \
  --region eu-central-1 \
  -H 'Content-Type: application/json' \
  -d '{
    "settings": {
        "index.knn": true
    },
    "mappings": {
        "properties": {
            "embedding": {
                "type": "knn_vector",
                "dimension": 1536,
                "method": {
                    "name": "hnsw",
                    "engine": "faiss"
                }
            },
            "text": {
                "type": "text"
            },
            "source_pdf": {
                "type": "keyword"
            }
        }
    }
}'