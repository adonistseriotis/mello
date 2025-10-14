import json
import boto3
import os
from opensearchpy import OpenSearch, RequestsHttpConnection
from aws_requests_auth.aws_auth import AWSRequestsAuth

# Environment Variables
OPENSEARCH_ENDPOINT = os.environ["OPENSEARCH_ENDPOINT"]
OPENSEARCH_INDEX = os.environ["OPENSEARCH_INDEX"]
EMBEDDING_MODEL_ID = "amazon.titan-embed-text-v1"
LLM_MODEL_ID = "anthropic.claude-3-sonnet-20240229-v1:0"

# Initialize AWS clients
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


def get_embedding(text):
    """Generates an embedding for text using Bedrock."""
    body = json.dumps({"inputText": text})
    response = bedrock_runtime.invoke_model(
        body=body,
        modelId=EMBEDDING_MODEL_ID,
        accept="application/json",
        contentType="application/json",
    )
    response_body = json.loads(response.get("body").read())
    return response_body.get("embedding")


def search_opensearch(query_embedding, top_k=5):
    """Performs a k-NN search on the OpenSearch index."""
    query = {
        "size": top_k,
        "query": {"knn": {"embedding": {"vector": query_embedding, "k": top_k}}},
    }
    response = opensearch_client.search(index=OPENSEARCH_INDEX, body=query)
    return [hit["_source"]["text"] for hit in response["hits"]["hits"]]


def generate_response(context, question):
    """Generates a final answer using the LLM, context, and question."""
    prompt = f"""
Human: You are an expert AI assistant. Use the following context from PDF documents to answer the question.
Provide a concise answer based only on the provided context. If the answer is not in the context, say 'I could not find the answer in the provided documents.'

Context:
{"\n".join(context)}

Question: {question}

Assistant:
"""

    body = json.dumps(
        {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": prompt}],
                }
            ],
        }
    )

    response = bedrock_runtime.invoke_model(
        body=body,
        modelId=LLM_MODEL_ID,
        accept="application/json",
        contentType="application/json",
    )
    response_body = json.loads(response.get("body").read())
    return response_body["content"][0]["text"]


def handler(event, context):
    print("Received event:", json.dumps(event))

    try:
        # Extract question from the request body
        body = json.loads(event.get("body", "{}"))
        question = body.get("question")

        if not question:
            return {
                "statusCode": 400,
                "body": json.dumps(
                    {"error": "Question is missing from the request body"}
                ),
            }

        # 1. Generate embedding for the question
        query_embedding = get_embedding(question)

        # 2. Retrieve relevant context from OpenSearch
        retrieved_chunks = search_opensearch(query_embedding)

        # 3. Generate the final response
        answer = generate_response(retrieved_chunks, question)

        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",  # For CORS
            },
            "body": json.dumps({"answer": answer}),
        }

    except Exception as e:
        print(f"Error: {e}")
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
