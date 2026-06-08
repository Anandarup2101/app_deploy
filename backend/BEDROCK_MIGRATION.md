# AWS Bedrock Migration Guide

## Overview
This project has been migrated from **Azure OpenAI** to **AWS Bedrock** as the LLM provider. All necessary changes have been made to support the AWS Bedrock Invoke API for model interaction.

## Changes Made

### 1. New LLM Provider Module
**File**: `backend/utils/llm.py` (NEW)
- Created a new AWS Bedrock LLM provider with:
  - **BedrockProvider**: Main provider class supporting hybrid authentication
  - **LLMService**: Service wrapper for chat operations
  - **LLMResponse**: Dataclass for structured responses
  
**Features**:
- **Dual Authentication Support**:
  - Primary: AWS IAM credentials with SigV4 signing (boto3)
  - Fallback: Bearer token authentication (AWS_BEARER_TOKEN_BEDROCK)
- **Streaming Support**: Native Bedrock streaming with boto3, word-chunking fallback for bearer tokens
- **Comprehensive Error Handling**: Detailed logging and error messages
- **Model Configuration**: Configurable model IDs via environment variables

### 2. Updated LLM Graph Module
**File**: `backend/utils/llm_graph.py` (MODIFIED)
- Removed: Azure OpenAI client imports and initialization
- Added: Bedrock LLM service import
- **Key Changes**:
  - All LLM node functions are now **async**: `dashboard_overview_node`, `global_shap_summary_node`, `global_shap_bar_node`, `waterfall_explanation_node`, `smart_ask_node`
  - Updated helper functions to async: `_call_llm()` and `_call_llm_with_memory()`
  - Made graph functions async: `run_llm_task()` and `run_global_shap_explanations()`
  - Graph now uses `ainvoke()` instead of `invoke()` for async execution
  - System prompts are passed directly to Bedrock (no longer wrapped in messages array)

### 3. Updated FastAPI Application
**File**: `backend/app.py` (MODIFIED)
- Made endpoints async where needed:
  - `@app.post("/llm/dashboard-overview")` - Now awaits `run_llm_task()`
  - `@app.get("/global-shap")` - Now awaits `run_global_shap_explanations()` with async decorator
  - `@app.post("/llm/waterfall-explanation")` - Now awaits `run_llm_task()`
  - `@app.post("/llm/ask")` - Now awaits `run_llm_task()`
- All LLM operations now properly handle async/await patterns

### 4. Updated Dependencies
**File**: `backend/requirements.txt` (MODIFIED)
- **Removed**: `openai` (Azure OpenAI SDK)
- **Added**: 
  - `boto3` - AWS SDK for Bedrock service calls
  - `httpx` - Async HTTP client for bearer token fallback

### 5. Environment Configuration Template
**File**: `backend/.env.example` (NEW)
- Provides template for AWS Bedrock configuration
- Documents both authentication methods
- Includes model selection options
- Clear comments for setup instructions

## Setup Instructions

### Prerequisites
1. Python 3.9+
2. AWS Account with Bedrock API access
3. pip package manager

### Step 1: Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### Step 2: Configure AWS Authentication
Choose ONE of the following methods:

#### Option A: AWS IAM Credentials (Recommended)
1. Create AWS IAM user with Bedrock permissions
2. Generate access key and secret key
3. Create `.env` file in backend directory:
```
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
BEDROCK_MODEL_ID=us.anthropic.claude-haiku-4-5-20251001-v1:0
```

#### Option B: Bearer Token Authentication
1. Obtain API key from AWS Bedrock
2. Create `.env` file in backend directory:
```
AWS_REGION=us-east-1
AWS_BEARER_TOKEN_BEDROCK=bedrock-api-key-xxxxxxxxxxxx
BEDROCK_MODEL_ID=us.anthropic.claude-haiku-4-5-20251001-v1:0
```

### Step 3: Verify Configuration
Run a quick test to verify Bedrock connectivity:
```bash
python -c "from utils.llm import llm_service; print(f'Bedrock configured: {llm_service.bedrock.configured()}')"
```

### Step 4: Start the Application
```bash
uvicorn app:app --reload
```

## Model Options
Available Claude models through AWS Bedrock:
- `us.anthropic.claude-haiku-4-5-20251001-v1:0` (Recommended for performance)
- `us.anthropic.claude-sonnet-4-20250514-v1:0` (Balanced)
- `us.anthropic.claude-opus-4-1-20250805-v1:0` (Most capable)

Change model by setting `BEDROCK_MODEL_ID` in `.env`

## API Changes for Developers

### Before (Azure OpenAI)
```python
response = client.chat.completions.create(
    model=DEPLOYMENT_NAME,
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
    temperature=0.2,
    max_tokens=350,
)
answer = str(response.choices[0].message.content or "")
```

### After (AWS Bedrock)
```python
response = await llm_service.chat(
    messages=[{"role": "user", "content": user_prompt}],
    system=system_prompt,
    max_tokens=350,
)
answer = response.text
```

## Features

### Logging
- All Bedrock operations are logged to `ai.llm` logger
- Debug level logs show model IDs and authentication methods
- Error logs include detailed failure information (truncated for security)

### Error Handling
- Clear error messages for authentication failures
- Fallback support: If boto3 fails, automatically tries bearer token
- Detailed logging of all API errors and retries

### Conversation Memory
- Chat memory is preserved across requests using `CHAT_MEMORY` dictionary
- System prompts are applied per-request
- Memory can be cleared per session or globally

## Troubleshooting

### "Bedrock not configured" Error
- Verify `.env` file exists in backend directory
- Check AWS credentials are set correctly
- For IAM: Ensure `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` are set
- For Bearer token: Ensure `AWS_BEARER_TOKEN_BEDROCK` starts with `bedrock-api-key-`

### "Empty response content" Warning
- Check model ID is valid and accessible
- Verify AWS region is correct
- Check AWS account has Bedrock API access

### Async/Await Issues
- All endpoints calling LLM functions must be async
- Use `await` when calling `run_llm_task()` or `run_global_shap_explanations()`
- Ensure FastAPI route decorator uses proper async handling

## Performance Considerations

### Response Times
- First call may be slower (model initialization)
- Typical latency: 1-3 seconds for standard prompts
- Streaming responses emit word-by-word for better UX

### Cost Optimization
- Claude Haiku is most cost-effective for this use case
- Consider request batching for bulk operations
- Monitor usage through AWS CloudWatch

## Security Best Practices

1. **Never commit `.env` file** - Use `.env.example` as template
2. **Rotate credentials regularly** - Change AWS access keys periodically
3. **Use IAM roles in production** - Avoid hardcoding credentials
4. **Enable AWS CloudTrail** - Audit all Bedrock API calls
5. **Restrict model access** - Use IAM policies to limit model access

## Migration Rollback

If you need to revert to Azure OpenAI:
1. Restore original `llm_graph.py` from version control
2. Restore original `app.py` endpoint implementations
3. Restore original `requirements.txt`
4. Update import statements to use Azure OpenAI client

## Support

For issues or questions:
1. Check AWS Bedrock documentation: https://docs.aws.amazon.com/bedrock/
2. Review Boto3 documentation: https://boto3.amazonaws.com/
3. Check application logs: `tail -f app.log`
