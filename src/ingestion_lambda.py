import json
import boto3
import os
import io
from pypdf import PdfReader
from opensearchpy import OpenSearch, RequestsHttpConnection
from opensearchpy.helpers import bulk
from aws_requests_auth.aws_auth import AWSRequestsAuth

# Environment Variables
S3_BUCKET_NAME = os.environ["S3_BUCKET_NAME"]
OPENSEARCH_ENDPOINT = os.environ[
    "OPENSEARCH_ENDPOINT"
]  # e.g., 'xxxx.aoss.us-east-1.amazonaws.com'
OPENSEARCH_INDEX = os.environ["OPENSEARCH_INDEX"]
EMBEDDING_MODEL_ID = "amazon.titan-text-express-v1"

# Initialize AWS clients
s3 = boto3.client("s3")
bedrock_runtime = boto3.client("bedrock-runtime")

# Initialize OpenSearch client
auth = AWSRequestsAuth(
    aws_access_key=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
    aws_token=os.environ["AWS_SESSION_TOKEN"],
    aws_host=OPENSEARCH_ENDPOINT,
    aws_region=os.environ["AWS_REGION"],
    aws_service="aoss",
)

opensearch_client = OpenSearch(
    hosts=[{"host": OPENSEARCH_ENDPOINT, "port": 443}],
    http_auth=auth,
    use_ssl=True,
    verify_certs=True,
    connection_class=RequestsHttpConnection,
)


def get_pdf_text(bucket, key):
    """Downloads a PDF from S3 and extracts its text."""
    try:
        s3_object = s3.get_object(Bucket=bucket, Key=key)
        pdf_content = s3_object["Body"].read()

        pdf_reader = PdfReader(io.BytesIO(pdf_content))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text()
        return text
    except Exception as e:
        print(f"Error reading PDF {key}: {e}")
        return None


def chunk_text(text, chunk_size=1000, overlap=200):
    """Splits text into overlapping chunks."""
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def get_embedding(text_chunk):
    """Generates an embedding for a text chunk using Bedrock."""
    body = json.dumps({"inputText": text_chunk, "dimensions": 1536})
    response = bedrock_runtime.invoke_model(
        body=body,
        modelId=EMBEDDING_MODEL_ID,
        accept="application/json",
        contentType="application/json",
    )
    response_body = json.loads(response.get("body").read())
    return response_body.get("embedding")


def handler(event, context):
    print("Received event:", json.dumps(event))

    # Get the S3 bucket and object key from the event
    bucket = event["Records"][0]["s3"]["bucket"]["name"]
    key = event["Records"][0]["s3"]["object"]["key"]

    # 1. Extract Text
    full_text = get_pdf_text(bucket, key)
    if not full_text:
        return {"statusCode": 500, "body": "Failed to extract text from PDF."}

    # 2. Chunk Text
    text_chunks = chunk_text(full_text)

    # 3. Generate Embeddings and prepare for bulk indexing
    documents = []
    for i, chunk in enumerate(text_chunks):
        embedding = get_embedding(chunk)
        if embedding:
            documents.append(
                {
                    "_index": OPENSEARCH_INDEX,
                    "_id": f"{key}-{i}",
                    "_source": {
                        "text": chunk,
                        "embedding": embedding,
                        "source_pdf": key,
                    },
                }
            )

    # 4. Bulk index into OpenSearch
    if documents:
        try:
            success, failed = bulk(opensearch_client, documents)
            print(f"Successfully indexed {success} documents.")
            if failed:
                print(f"Failed to index {len(failed)} documents.")
        except Exception as e:
            print(f"Error during bulk indexing: {e}")
            return {"statusCode": 500, "body": "Error indexing documents."}

    return {
        "statusCode": 200,
        "body": json.dumps(f"Successfully processed and indexed {key}"),
    }
